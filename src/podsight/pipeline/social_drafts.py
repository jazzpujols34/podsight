"""Step 5: generate social drafts for summaries that have none (or changed).

Writes data/{podcast}/social_drafts/{stem}/{platform}.json. Telegram is the
only platform pushed automatically; the others feed the web UI.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

from podsight.config import PodcastConfig, get_podcast_config, parse_episode_range
from podsight.episodes import EpisodeId, episode_stem, summary_files
from podsight.pipeline.isolation import Failure, attempt, report
from podsight.social.draft import DraftManager, SocialDraft
from podsight.social.formatters import (
    BaseFormatter,
    InstagramFormatter,
    LineFormatter,
    SummaryContent,
    TelegramFormatter,
    ThreadsFormatter,
    TwitterFormatter,
)
from podsight.social.image_generator import InstagramCardGenerator, pillow_available

FORMATTERS: dict[str, BaseFormatter] = {
    "twitter": TwitterFormatter(),
    "threads": ThreadsFormatter(),
    "line": LineFormatter(),
    "instagram": InstagramFormatter(),
    "telegram": TelegramFormatter(),
}


def summary_hash(path: Path) -> str:
    """Short content hash used to detect an edited summary."""
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


def summaries_to_process(
    podcast: PodcastConfig, ep_range: tuple[int, int] | None = None, regenerate: bool = False
) -> list[Path]:
    """Summaries whose draft is missing or stale, newest first."""
    manager = DraftManager(podcast.data_dir)
    pending = []
    for path in summary_files(podcast):
        eid = EpisodeId.parse(podcast.id_scheme, episode_stem(path))
        if ep_range and eid.number is not None and not ep_range[0] <= eid.number <= ep_range[1]:
            continue
        draft = manager.get_draft(episode_stem(path))
        if draft and not regenerate and draft.summary_hash in _accepted_hashes(path):
            continue
        pending.append((eid.sort_key, path.name, path))
    return [path for _, _, path in sorted(pending, reverse=True)]


def _accepted_hashes(path: Path) -> set[str]:
    """Current hash plus the legacy MD5 form, so old drafts are not all redone."""
    legacy = hashlib.md5(path.read_bytes(), usedforsecurity=False).hexdigest()[:12]
    return {summary_hash(path), legacy}


def generate_drafts(podcast: PodcastConfig, path: Path) -> SocialDraft:
    """Write every platform's draft for one summary. Raises if Telegram fails."""
    stem = episode_stem(path)
    content = SummaryContent.from_summary_file(
        path, episode_id=stem, podcast_name=podcast.name, host=podcast.host,
        podcast_slug=podcast.slug,
    )
    manager = DraftManager(podcast.data_dir)
    draft = SocialDraft(episode_id=stem, podcast=podcast.slug, summary_hash=summary_hash(path))

    for platform, formatter in FORMATTERS.items():
        if platform == "telegram":
            # The one platform that is published automatically: failing here fails the episode.
            manager.save_platform_content(stem, platform, formatter.format(content))
        else:
            result = attempt(f"{platform} draft for {stem}", formatter.format, content)
            if isinstance(result, Failure):
                report(result, prefix="WARNING")
                draft.platforms[platform].status = "failed"
                draft.platforms[platform].error = str(result.error)
                continue
            manager.save_platform_content(stem, platform, result)
        draft.platforms[platform].status = "pending"

    if pillow_available():
        image_config = (manager.get_platform_content(stem, "instagram") or {}).get("image_config", {})
        InstagramCardGenerator().generate(image_config, manager.get_draft_dir(stem) / "instagram_card.png")
        draft.platforms["instagram"].image_file = "instagram_card.png"

    manager.save_draft(draft)
    return draft


def run(
    podcast: PodcastConfig,
    ep_range: tuple[int, int] | None = None,
    regenerate: bool = False,
    dry_run: bool = False,
) -> int:
    print(f"Social drafts: {podcast.name}")
    if not pillow_available():
        print("Pillow not installed: skipping Instagram cards (install the 'ui' extra to enable).")
    summaries = summaries_to_process(podcast, ep_range, regenerate)
    if not summaries:
        print("No summaries need social drafts.")
        return 0
    if dry_run:
        for path in summaries:
            print(f"  would generate {path.name}")
        return 0

    failed = 0
    for path in summaries:
        result = attempt(path.name, generate_drafts, podcast, path)
        if isinstance(result, Failure):
            report(result)
            failed += 1
            continue
        print(f"  Done {episode_stem(path)[:40]}")
    print(f"Complete: {len(summaries) - failed} succeeded, {failed} failed")
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--podcast", help="Podcast slug (default: $PODCAST or configured default)")
    parser.add_argument("--ep", help="Episode or range, e.g. 620 or 620-625")
    parser.add_argument("--regenerate", action="store_true", help="Regenerate existing drafts")
    parser.add_argument("--dry-run", action="store_true", help="List work without writing")
    args = parser.parse_args(argv)
    return run(
        get_podcast_config(args.podcast),
        ep_range=parse_episode_range(args.ep) if args.ep else None,
        regenerate=args.regenerate,
        dry_run=args.dry_run,
    )


if __name__ == "__main__":
    sys.exit(main())
