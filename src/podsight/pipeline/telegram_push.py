"""Push queued episodes to Telegram. Runs AFTER the site deploy is live."""
from __future__ import annotations

import json
import os
import re
import sys
import time
from typing import Any

import requests

from podsight.config import PodcastConfig, get_podcast_config
from podsight.episodes import EpisodeId, find_draft_dir, mark_published, published_ids
from podsight.pipeline.orchestrator import log, pending_file
from podsight.social.publishers.telegram import TelegramPublisher

DEPLOY_WAIT_RETRIES = 5
_HREF = re.compile(r'href="(https://[^"]+)"')


def load_draft(podcast: PodcastConfig, eid: EpisodeId) -> dict[str, Any] | None:
    """The episode's Telegram draft, or None if it has none."""
    folder = find_draft_dir(podcast, eid)
    if folder is None:
        return None
    draft: dict[str, Any] = json.loads((folder / "telegram.json").read_text(encoding="utf-8"))
    return draft


def episode_url(draft: dict[str, Any]) -> str | None:
    """The page URL a draft links to. Read from the draft, never re-derived."""
    match = _HREF.search(draft.get("message", ""))
    return match.group(1) if match else None


def verify_url_live(url: str, max_retries: int = 5, retry_delay: int = 30) -> bool:
    """True once the URL answers 200."""
    for attempt in range(1, max_retries + 1):
        try:
            status: int | str = requests.head(url, timeout=10, allow_redirects=True).status_code
        except requests.RequestException as e:
            status = str(e)
        if status == 200:
            return True
        log(f"  URL check {attempt}/{max_retries}: {url} -> {status}")
        if attempt < max_retries:
            time.sleep(retry_delay)
    return False


def push_episode(
    podcast: PodcastConfig, eid: EpisodeId, publisher: TelegramPublisher, url_retries: int
) -> str:
    """Push one episode. Returns 'pushed', 'skipped' or 'failed'."""
    if eid in published_ids(podcast):
        log(f"  Skipping {eid} (already published)")
        return "skipped"
    draft = load_draft(podcast, eid)
    if draft is None:
        log(f"  No Telegram draft for {podcast.slug} {eid}")
        return "failed"
    url = episode_url(draft)
    if url is None or not verify_url_live(url, max_retries=url_retries):
        log(f"  Page not live for {podcast.slug} {eid}: {url}")
        return "failed"

    result = publisher.publish(draft)
    if not result.success:
        log(f"  Telegram push failed for {podcast.slug} {eid}: {result.error}")
        return "failed"
    mark_published(podcast, eid)
    log(f"  Pushed {podcast.slug} {eid}")
    return "pushed"


def run() -> int:
    log("PodSight Telegram batch push")
    queue = pending_file()
    if not os.environ.get("TELEGRAM_BOT_TOKEN") or not os.environ.get("TELEGRAM_CHAT_ID"):
        log("ERROR: TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID required")
        return 1
    if not queue.exists():
        log("No pending episodes to push")
        return 0

    pending = json.loads(queue.read_text(encoding="utf-8"))
    publisher = TelegramPublisher()
    outcomes = []
    for item in pending:
        podcast = get_podcast_config(item["podcast"])
        if not podcast.public:
            log(f"  Refusing to push non-public podcast {podcast.slug}")
            outcomes.append("failed")
            continue
        eid = EpisodeId.parse(podcast.id_scheme, item["episode_id"])
        # Only the first page check waits out a slow deploy; after that the
        # deploy is either confirmed or not coming, so later checks are quick.
        url_retries = DEPLOY_WAIT_RETRIES if not outcomes else 1
        outcomes.append(push_episode(podcast, eid, publisher, url_retries))

    # Unpushed episodes stay "unpublished" and are re-queued by the next run.
    queue.unlink()
    log(f"Pushed {outcomes.count('pushed')}/{len(pending)} episode(s)")
    return 1 if "failed" in outcomes else 0


def main() -> int:
    return run()


if __name__ == "__main__":
    sys.exit(main())
