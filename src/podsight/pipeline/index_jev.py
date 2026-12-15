"""
Step 6 (optional): Index episodes with TypeSafe Jev for company/topic/view search tags.

For each episode in data/{podcast}/transcripts/*.json that also has a summary
but no index file yet (or every episode in --episodes with --force), asks Jev
three questions per ~60s window (company / topic / view) and writes
data/{podcast}/index/{episode_id}.json. See podsight/pipeline/jev_index.py.

This step is OPTIONAL and must never break the pipeline chain (Rule 11's
"loud but non-fatal" pattern):
  - Missing TYPESAFE_API_KEY -> loud WARNING to stderr, exit 0 (skip entirely).
  - One episode's Jev calls fail -> WARNING for that episode, skip it,
    continue with the rest, still exit 0.
  - A programming error (bad arguments, unreadable transcript JSON) exits 1.

Usage:
    podsight step index --podcast gooaye                  # everything missing an index
    podsight step index --podcast gooaye --episodes 688 --force
"""

from __future__ import annotations

import argparse
import os
import sys

from podsight.config import PodcastConfig, get_podcast_config, parse_episode_range
from podsight.episodes import EpisodeId, summary_path
from podsight.pipeline import jev_index
from podsight.pipeline.isolation import Failure, attempt, report


def episodes_to_index(
    podcast: PodcastConfig, ep_range: tuple[int, int] | None = None, force: bool = False
) -> list[str]:
    """Stems with a transcript and a summary that lack an index file.

    With `force`, every stem in range. A range only selects numbered episodes.
    """
    stems = []
    for transcript_file in sorted(podcast.transcript_dir.glob("*.json")):
        stem = transcript_file.stem
        if ep_range:
            number = EpisodeId.parse(podcast.id_scheme, stem).number
            if number is None or not ep_range[0] <= number <= ep_range[1]:
                continue
        if not summary_path(podcast, stem).exists():
            continue
        if (podcast.index_dir / f"{stem}.json").exists() and not force:
            continue
        stems.append(stem)
    return stems


def run(podcast: PodcastConfig, ep_range: tuple[int, int] | None = None, force: bool = False) -> int:
    api_key = os.environ.get("TYPESAFE_API_KEY")
    if not api_key:
        print("WARNING: TYPESAFE_API_KEY not set, skipping Jev index", file=sys.stderr)
        return 0

    stems = episodes_to_index(podcast, ep_range, force)
    print(f"Jev index (optional): {podcast.name}")
    if not stems:
        print("No episodes need Jev indexing.")
        return 0

    indexed = skipped = 0
    for stem in stems:
        print(f"Indexing {stem}...")
        result = attempt(
            f"Jev index failed for {stem}",
            jev_index.index_episode, podcast.slug, stem, api_key=api_key, data_dir=podcast.data_dir,
        )
        if isinstance(result, Failure):
            report(result, prefix="WARNING:")
            skipped += 1
            continue
        print(f"  Indexed {len(result['windows'])} window(s), ${result['usage']['cost_usd']:.4f}")
        indexed += 1

    print(f"Complete: {indexed} indexed, {skipped} skipped")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--podcast", help="Podcast slug (default: $PODCAST or configured default)")
    parser.add_argument("--episodes", help="Episode or range, e.g. 620 or 620-625")
    parser.add_argument("--force", action="store_true", help="Re-index existing index files")
    args = parser.parse_args(argv)
    return run(
        get_podcast_config(args.podcast),
        ep_range=parse_episode_range(args.episodes) if args.episodes else None,
        force=args.force,
    )


if __name__ == "__main__":
    sys.exit(main())
