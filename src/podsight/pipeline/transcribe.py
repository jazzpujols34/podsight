"""Step 3: transcribe audio in data/{podcast}/audio into timestamped transcripts.

Writes {stem}.txt ("[MM:SS] text" lines) and {stem}.json (raw segments) to
data/{podcast}/transcripts, then deletes the audio.

Providers: groq (default, cloud), openai (cloud), local (faster-whisper).
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx

from podsight.config import (
    WHISPER_DEVICE,
    PodcastConfig,
    get_podcast_config,
    parse_episode_range,
    settings,
    whisper_provider,
)
from podsight.episodes import EpisodeId
from podsight.pipeline.isolation import Failure, attempt, report
from podsight.text import WHISPER_VOCAB_PROMPT, normalize_transcript_text

# Groq free tier is about 20 audio-minutes per hour; backoff handles real 429s.
GROQ_DELAY_SECONDS = int(os.environ.get("GROQ_DELAY_SECONDS", "60"))
GROQ_MAX_RETRIES = 5

Segment = dict[str, Any]


def format_timestamp(seconds: float) -> str:
    """Format seconds to [MM:SS] like SpotScribe."""
    minutes = int(seconds // 60)
    secs = int(seconds % 60)
    return f"[{minutes:02d}:{secs:02d}]"


def compress_audio_for_upload(audio_path: Path, max_size_mb: int = 24) -> Path:
    """Compress audio to fit within API limits. Returns path to compressed file."""
    file_size_mb = audio_path.stat().st_size / (1024 * 1024)

    if file_size_mb <= max_size_mb:
        return audio_path  # No compression needed

    # Check for required tools
    if not shutil.which("ffprobe"):
        raise RuntimeError("ffprobe not found. Install ffmpeg: brew install ffmpeg (macOS) or apt install ffmpeg (Linux)")
    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg not found. Install ffmpeg: brew install ffmpeg (macOS) or apt install ffmpeg (Linux)")

    # Calculate target bitrate to fit under limit
    # Get duration first
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(audio_path)],
        capture_output=True, text=True, check=False
    )

    try:
        duration = float(result.stdout.strip())
    except ValueError:
        raise RuntimeError(
            f"Failed to get audio duration from {audio_path}. ffprobe output: {result.stderr}"
        ) from None

    if duration <= 0:
        raise RuntimeError(f"Invalid audio duration ({duration}s) for {audio_path}")

    # Target: max_size_mb * 8 * 1024 kbits / duration seconds = bitrate kbps
    target_bitrate = int((max_size_mb * 8 * 1024) / duration * 0.9)  # 90% to be safe
    target_bitrate = max(32, min(target_bitrate, 128))  # Clamp between 32-128 kbps

    # Compress to temp file
    temp_dir = Path(tempfile.gettempdir())
    compressed_path = temp_dir / f"{audio_path.stem}_compressed.mp3"

    subprocess.run([
        "ffmpeg", "-y", "-i", str(audio_path),
        "-ac", "1",  # Mono
        "-ab", f"{target_bitrate}k",
        "-ar", "16000",  # 16kHz sample rate (good for speech)
        str(compressed_path)
    ], capture_output=True, check=True)

    return compressed_path


def transcribe_with_groq(audio_path: Path) -> list[Segment]:
    """Transcribe using Groq's Whisper API. Returns segments with timestamps."""
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        raise ValueError("GROQ_API_KEY environment variable not set")

    # Compress if needed (Groq limit is 25MB)
    compressed_path = compress_audio_for_upload(audio_path, max_size_mb=24)
    is_compressed = compressed_path != audio_path

    try:
        url = "https://api.groq.com/openai/v1/audio/transcriptions"

        with open(compressed_path, "rb") as audio_file:
            files = {
                "file": (audio_path.name, audio_file, "audio/mpeg"),
            }
            data = {
                "model": "whisper-large-v3",
                "language": settings().whisper.language,
                "response_format": "verbose_json",
                "temperature": 0,
                # Biases decoding toward domain jargon. Partial fix only -
                # apply_term_corrections() is what guarantees the result.
                "prompt": WHISPER_VOCAB_PROMPT,
            }
            headers = {
                "Authorization": f"Bearer {api_key}",
            }

            # Use longer timeout for large files
            with httpx.Client(timeout=600.0) as client:
                response = client.post(url, files=files, data=data, headers=headers)
                response.raise_for_status()
                result = response.json()

    finally:
        # Clean up compressed file
        if is_compressed and compressed_path.exists():
            compressed_path.unlink()

    # Parse segments. Normalization happens centrally in main().
    segments = []
    for seg in result.get("segments", []):
        segments.append({
            'start': seg.get('start', 0),
            'end': seg.get('end', 0),
            'text': seg.get('text', '').strip()
        })

    # If no segments, create one from full text
    if not segments and result.get("text"):
        segments.append({
            'start': 0,
            'end': result.get('duration', 0),
            'text': result.get('text', '').strip()
        })

    return segments


def transcribe_with_faster_whisper(model: Any, audio_path: Path) -> list[Segment]:
    """Transcribe using faster-whisper. Returns segments."""
    segments, _info = model.transcribe(
        str(audio_path),
        language=settings().whisper.language,
        beam_size=5,
        word_timestamps=False,
        vad_filter=True,  # Filter out silence
    )

    results = []
    for segment in segments:
        results.append({
            'start': segment.start,
            'end': segment.end,
            'text': segment.text.strip()
        })
    return results


def transcribe_with_openai_api(audio_path: Path) -> list[Segment]:
    """Transcribe using OpenAI Whisper API. Returns segments."""
    import openai

    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise ValueError("OPENAI_API_KEY environment variable not set")

    # Compress if needed (OpenAI limit is 25MB)
    compressed_path = compress_audio_for_upload(audio_path, max_size_mb=24)
    is_compressed = compressed_path != audio_path

    client = openai.OpenAI(api_key=api_key)

    try:
        with open(compressed_path, "rb") as audio_file:
            # Use verbose_json to get timestamps
            response = client.audio.transcriptions.create(
                model="whisper-1",
                file=audio_file,
                language=settings().whisper.language,
                response_format="verbose_json",
                prompt=WHISPER_VOCAB_PROMPT,
                timestamp_granularities=["segment"]
            )
    finally:
        # Clean up compressed file
        if is_compressed and compressed_path.exists():
            compressed_path.unlink()

    results = []
    for segment in response.segments:
        results.append({
            'start': segment['start'],
            'end': segment['end'],
            'text': segment['text'].strip()
        })
    return results


def format_transcript(segments: list[Segment]) -> str:
    """Segments as "[MM:SS] text" lines, skipping empty ones."""
    return "\n".join(
        f"{format_timestamp(seg['start'])} {seg['text']}" for seg in segments if seg["text"]
    )


def write_transcript(podcast: PodcastConfig, stem: str, segments: list[Segment]) -> int:
    """Normalise segments and write the .txt and .json pair. Returns text length.

    Normalising here, not per provider, keeps .txt and .json in sync.
    """
    for seg in segments:
        seg["text"] = normalize_transcript_text(seg["text"])
    text = format_transcript(segments)
    podcast.transcript_dir.mkdir(parents=True, exist_ok=True)
    (podcast.transcript_dir / f"{stem}.txt").write_text(text, encoding="utf-8")
    (podcast.transcript_dir / f"{stem}.json").write_text(
        json.dumps(segments, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return len(text)


def audio_to_process(
    podcast: PodcastConfig, ep_range: tuple[int | None, int | None], force: bool
) -> list[Path]:
    """Audio files in range that still need a transcript."""
    start, end = ep_range
    files = sorted(podcast.audio_dir.glob("*.mp3"))
    if start or end:
        files = [
            f for f in files
            if (number := EpisodeId.parse(podcast.id_scheme, f.stem).number) is not None
            and (start is None or number >= start)
            and (end is None or number <= end)
        ]
    if force:
        return files
    return [f for f in files if not (podcast.transcript_dir / f"{f.stem}.txt").exists()]


def select_provider(provider: str) -> Callable[[Path], list[Segment]]:
    """Transcription function for a provider. Raises if it cannot run."""
    if provider == "groq":
        if not os.environ.get("GROQ_API_KEY"):
            raise RuntimeError("GROQ_API_KEY environment variable not set")
        return transcribe_with_groq
    if provider == "openai":
        if not os.environ.get("OPENAI_API_KEY"):
            raise RuntimeError("OPENAI_API_KEY environment variable not set")
        return transcribe_with_openai_api
    if provider == "local":
        from faster_whisper import WhisperModel

        model = WhisperModel(
            settings().whisper.model.removeprefix("whisper-"),
            device=WHISPER_DEVICE,
            compute_type="int8",
        )
        return lambda audio: transcribe_with_faster_whisper(model, audio)
    raise RuntimeError(f"Unknown whisper provider: {provider}")


def transcribe_with_retry(
    transcribe: Callable[[Path], list[Segment]], audio_file: Path, max_retries: int
) -> list[Segment]:
    """Run one transcription, backing off on HTTP 429."""
    for try_number in range(1, max_retries + 1):
        result = attempt(audio_file.name, transcribe, audio_file)
        if not isinstance(result, Failure):
            return result
        if "429" not in str(result.error) or try_number == max_retries:
            raise result.error
        wait_seconds = 300 * try_number
        print(f"  Rate limited, waiting {wait_seconds // 60}min ({try_number}/{max_retries - 1})", flush=True)
        time.sleep(wait_seconds)
    raise RuntimeError("unreachable")


def transcribe_and_write(
    podcast: PodcastConfig,
    transcribe: Callable[[Path], list[Segment]],
    audio_file: Path,
    max_retries: int,
) -> int:
    """Transcribe one file and write its transcript. Returns the text length."""
    segments = transcribe_with_retry(transcribe, audio_file, max_retries)
    return write_transcript(podcast, audio_file.stem, segments)


def run(podcast: PodcastConfig, ep_range: tuple[int | None, int | None], force: bool) -> int:
    print(f"Transcribe: {podcast.name}")
    to_process = audio_to_process(podcast, ep_range, force)
    if not to_process:
        print("Nothing to transcribe.")
        return 0

    provider = whisper_provider()
    print(f"Provider: {provider}, {len(to_process)} file(s)")
    try:
        transcribe = select_provider(provider)
    except (RuntimeError, ImportError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    max_retries = GROQ_MAX_RETRIES if provider == "groq" else 3
    failed: list[Failure] = []
    for i, audio_file in enumerate(to_process):
        print(f"\n[{i + 1}/{len(to_process)}] {audio_file.stem[:40]}", flush=True)
        if provider == "groq" and i > 0:
            time.sleep(GROQ_DELAY_SECONDS)
        result = attempt(audio_file.name, transcribe_and_write, podcast, transcribe, audio_file, max_retries)
        if isinstance(result, Failure):
            report(result)
            failed.append(result)
            continue
        print(f"  Done ({result} chars)", flush=True)
        audio_file.unlink(missing_ok=True)

    print(f"\nTranscribed {len(to_process) - len(failed)}, failed {len(failed)}")
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--podcast", help="Podcast slug (default: $PODCAST or configured default)")
    parser.add_argument("--force", action="store_true", help="Re-transcribe existing transcripts")
    parser.add_argument("--ep", help="Episode or range, e.g. 620 or 615-620")
    args = parser.parse_args(argv)

    podcast = get_podcast_config(args.podcast)
    ep_range: tuple[int | None, int | None] = (podcast.episode_start, podcast.episode_end)
    if args.ep:
        ep_range = parse_episode_range(args.ep)
    return run(podcast, ep_range, args.force)


if __name__ == "__main__":
    sys.exit(main())
