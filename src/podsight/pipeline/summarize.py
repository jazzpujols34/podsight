"""Step 4: summarise transcripts that have no summary yet.

Reads data/{podcast}/transcripts/*.txt and writes
data/{podcast}/summaries/{stem}_summary.txt in Traditional Chinese.
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from podsight.config import PodcastConfig, get_podcast_config, parse_episode_range
from podsight.episodes import EpisodeId, summarized_ids, summary_path
from podsight.pipeline.isolation import Failure, attempt, report
from podsight.summary import summary_problems

DEFAULT_MODELS = {
    "gemini": "gemini-flash-lite-latest",
    "anthropic": "claude-opus-5",
    "openai": "gpt-4o",
}
MAX_TRANSCRIPT_CHARS = 100_000  # about 25k tokens
MAX_OUTPUT_TOKENS = 8192

DEFAULT_PROMPT = """Summarize this "{podcast_name}" podcast episode in Traditional Chinese.

Host: {host}

Include:
- 一句話總結
- 主要討論話題 (bullet points, 詳細說明每個話題)
- 提到的股票/ETF/標的
- {host} 的觀點或金句

Aim for 400-500 words. Be detailed but concise.

Transcript:
{transcript}"""


def build_prompt(podcast: PodcastConfig, transcript: str) -> str:
    """Prompt for one transcript: the podcast's custom_prompt.txt, else the default.

    Template variables: {podcast_name}, {host}, {transcript}, {episode_number}.
    A malformed custom prompt raises - falling back to the generic prompt would
    quietly ship a summary in the wrong format.
    """
    template = DEFAULT_PROMPT
    if podcast.custom_prompt_file.exists():
        template = podcast.custom_prompt_file.read_text(encoding="utf-8")
    try:
        return template.format(
            podcast_name=podcast.name,
            host=podcast.host,
            transcript=transcript,
            # Always "N/A": production prompts have only ever been rendered this
            # way. Passing the real number is a prompt change and needs the
            # prompt-eval check before it ships.
            episode_number="N/A",
        )
    except (KeyError, IndexError, ValueError) as e:
        raise ValueError(f"Malformed prompt template for {podcast.slug}: {e!r}") from e


def _summarize_with_anthropic(prompt: str, model: str) -> str:
    import anthropic

    client = anthropic.Anthropic(api_key=_require_env("ANTHROPIC_API_KEY"))
    message = client.messages.create(
        model=model, max_tokens=MAX_OUTPUT_TOKENS, messages=[{"role": "user", "content": prompt}]
    )
    return str(message.content[0].text)


def _summarize_with_openai(prompt: str, model: str) -> str:
    import openai

    client = openai.OpenAI(api_key=_require_env("OPENAI_API_KEY"))
    response = client.chat.completions.create(
        model=model, max_tokens=MAX_OUTPUT_TOKENS, messages=[{"role": "user", "content": prompt}]
    )
    return str(response.choices[0].message.content)


def _summarize_with_gemini(prompt: str, model: str) -> str:
    from google import genai
    from google.genai import types

    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY or GOOGLE_API_KEY environment variable not set")
    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=model,
        contents=[types.Content(role="user", parts=[types.Part.from_text(text=prompt)])],
        config=types.GenerateContentConfig(temperature=0.7, max_output_tokens=MAX_OUTPUT_TOKENS),
    )
    return str(response.text)


PROVIDERS: dict[str, Callable[[str, str], str]] = {
    "gemini": _summarize_with_gemini,
    "anthropic": _summarize_with_anthropic,
    "openai": _summarize_with_openai,
}


def _require_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"{name} environment variable not set")
    return value


def transcripts_to_process(
    podcast: PodcastConfig, ep_range: tuple[int, int] | None = None
) -> list[Path]:
    """Transcripts with no summary for their episode, newest first."""
    done = summarized_ids(podcast)
    pending = []
    for path in podcast.transcript_dir.glob("*.txt"):
        eid = EpisodeId.parse(podcast.id_scheme, path.stem)
        if ep_range and eid.number is not None and not ep_range[0] <= eid.number <= ep_range[1]:
            continue
        if eid not in done:
            pending.append((eid.sort_key, path.name, path))
    return [path for _, _, path in sorted(pending, reverse=True)]


class SummaryRejectedError(ValueError):
    """The model's output is missing sections every page and post depends on."""


def generate_valid_summary(generate: Callable[[], str], attempts: int = 2) -> str:
    """Call `generate` until its output passes `summary_problems`.

    Nothing is written for a rejected summary, so the episode stays pending
    and the next pipeline run tries again instead of publishing a broken page.
    """
    problems: list[str] = []
    for attempt_number in range(1, attempts + 1):
        summary = generate()
        problems = summary_problems(summary)
        if not problems:
            return summary
        print(f"  Rejected summary (attempt {attempt_number}/{attempts}): {'; '.join(problems)}")
    raise SummaryRejectedError("; ".join(problems))


def summarize_transcript(
    podcast: PodcastConfig, transcript_path: Path, provider: str, model: str
) -> str:
    """Generate and save the summary for one transcript. Returns the summary."""
    transcript = transcript_path.read_text(encoding="utf-8")
    if len(transcript) > MAX_TRANSCRIPT_CHARS:
        print(f"  WARNING: transcript truncated {len(transcript):,} -> {MAX_TRANSCRIPT_CHARS:,} chars")
        transcript = transcript[:MAX_TRANSCRIPT_CHARS] + "\n\n[Transcript truncated due to length...]"

    summary = generate_valid_summary(
        lambda: PROVIDERS[provider](build_prompt(podcast, transcript), model)
    )
    podcast.summary_dir.mkdir(parents=True, exist_ok=True)
    summary_path(podcast, transcript_path.stem).write_text(summary, encoding="utf-8")
    return summary


def run(
    podcast: PodcastConfig,
    provider: str,
    model: str,
    ep_range: tuple[int, int] | None = None,
    parallel: int = 1,
    dry_run: bool = False,
) -> int:
    print(f"Summarize: {podcast.name} ({provider} / {model})")
    transcripts = transcripts_to_process(podcast, ep_range)
    if not transcripts:
        print("No transcripts need summarization.")
        return 0
    for path in transcripts[:10]:
        print(f"  - {path.name}")
    if dry_run:
        print("Dry run - no API calls made.")
        return 0

    def work(path: Path) -> Failure | None:
        result = attempt(path.stem[:30], summarize_transcript, podcast, path, provider, model)
        if isinstance(result, Failure):
            report(result)
            return result
        print(f"  Done {path.stem[:30]} ({len(result)} chars)", flush=True)
        return None

    started = time.time()
    with ThreadPoolExecutor(max_workers=parallel) as executor:
        errors = [failure for failure in executor.map(work, transcripts) if failure]
    print(f"Complete: {len(transcripts) - len(errors)} succeeded, {len(errors)} failed "
          f"in {time.time() - started:.1f}s")
    return 1 if errors else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--podcast", help="Podcast slug (default: $PODCAST or configured default)")
    parser.add_argument("--provider", choices=sorted(PROVIDERS),
                        default=os.environ.get("SUMMARY_PROVIDER") or "gemini")
    parser.add_argument("--model", help="Model id (default: per provider)")
    parser.add_argument("--ep", help="Episode or range, e.g. 620 or 620-625")
    parser.add_argument("--dry-run", action="store_true", help="List work without calling the API")
    parser.add_argument("--parallel", "-p", type=int, default=1, help="Parallel workers (1-5)")
    args = parser.parse_args(argv)

    return run(
        get_podcast_config(args.podcast),
        provider=args.provider,
        model=args.model or DEFAULT_MODELS[args.provider],
        ep_range=parse_episode_range(args.ep) if args.ep else None,
        parallel=max(1, min(5, args.parallel)),
        dry_run=args.dry_run,
    )


if __name__ == "__main__":
    sys.exit(main())
