"""Step 2: download audio for feed episodes that have no transcript yet."""
from __future__ import annotations

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import requests
from tqdm import tqdm

from podsight.config import PodcastConfig, get_podcast_config, settings
from podsight.episodes import EpisodeId, audio_stem, feed_entries, transcribed_ids


def episodes_to_download(podcast: PodcastConfig) -> list[dict[str, Any]]:
    """Feed entries in the configured range that still need audio.

    One entry per episode identity: a publisher that re-uploads an episode
    under an edited title must not produce a second transcript and summary
    for the same URL (yutinghao 2026-12-09 did exactly that).
    """
    done = transcribed_ids(podcast)
    seen: set[EpisodeId] = set()
    selected = []
    for entry in feed_entries(podcast):
        number = entry.get("episode_number")
        if podcast.episode_start or podcast.episode_end:
            if number is None:
                continue
            if podcast.episode_start and number < podcast.episode_start:
                continue
            if podcast.episode_end and number > podcast.episode_end:
                continue
        if not entry.get("audio_url"):
            continue
        eid = EpisodeId.from_feed_entry(podcast, entry) or EpisodeId("other", raw=audio_stem(podcast, entry))
        if eid in done or eid in seen:
            continue
        seen.add(eid)
        selected.append(entry)
    return selected


def download_episode(entry: dict[str, Any], output_path: Path, retries: int) -> dict[str, Any]:
    """Download one episode's audio to `output_path`. Returns a status record."""
    if output_path.exists():
        return {"file": output_path.name, "status": "exists"}

    error = "no attempts made"
    for _ in range(retries):
        partial = output_path.with_suffix(".part")
        try:
            response = requests.get(entry["audio_url"], stream=True, timeout=60)
            response.raise_for_status()
            with partial.open("wb") as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            partial.replace(output_path)
            return {"file": output_path.name, "status": "success"}
        except (requests.RequestException, OSError) as e:
            error = str(e)
            partial.unlink(missing_ok=True)
    return {"file": output_path.name, "status": "failed", "error": error}


def run(podcast: PodcastConfig) -> int:
    print(f"Download: {podcast.name}")
    if not podcast.episodes_file.exists():
        print(f"ERROR: {podcast.episodes_file} not found. Run the rss step first.", file=sys.stderr)
        return 1

    entries = episodes_to_download(podcast)
    if not entries:
        print("Nothing to download.")
        return 0

    podcast.audio_dir.mkdir(parents=True, exist_ok=True)
    config = settings().download
    counts = {"success": 0, "exists": 0, "failed": 0}
    failures = []
    print(f"Downloading {len(entries)} episode(s) with {config.workers} workers")
    with ThreadPoolExecutor(max_workers=config.workers) as executor:
        futures = [
            executor.submit(
                download_episode, entry,
                podcast.audio_dir / f"{audio_stem(podcast, entry)}.mp3", config.retry,
            )
            for entry in entries
        ]
        for future in tqdm(as_completed(futures), total=len(futures), desc="Downloading"):
            result = future.result()
            counts[result["status"]] += 1
            if result["status"] == "failed":
                failures.append(result)

    print(f"Success: {counts['success']}, already present: {counts['exists']}, failed: {counts['failed']}")
    for failure in failures[:10]:
        print(f"  FAILED {failure['file']}: {failure['error']}", file=sys.stderr)
    return 1 if failures else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--podcast", help="Podcast slug (default: $PODCAST or configured default)")
    args = parser.parse_args(argv)
    return run(get_podcast_config(args.podcast))


if __name__ == "__main__":
    sys.exit(main())
