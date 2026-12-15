"""Step 1: parse the podcast RSS feed into data/{podcast}/episodes.json."""
from __future__ import annotations

import argparse
import json
import sys
import time
from typing import Any

import feedparser
import requests

from podsight.config import PodcastConfig, get_podcast_config

RETRY_DELAYS = (5, 10, 20)


def parse_duration(duration_str: str) -> int:
    """Duration in seconds from HH:MM:SS, MM:SS or plain seconds."""
    if not duration_str:
        return 0
    if duration_str.isdigit():
        return int(duration_str)
    parts = duration_str.split(":")
    try:
        if len(parts) == 3:
            return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
        if len(parts) == 2:
            return int(parts[0]) * 60 + int(parts[1])
    except ValueError:
        return 0
    return 0


def fetch_feed(url: str) -> feedparser.FeedParserDict:
    """Fetch and parse a feed, retrying network errors and empty responses."""
    last_error: Exception | None = None
    for attempt, delay in enumerate(RETRY_DELAYS, start=1):
        try:
            response = requests.get(url, timeout=60)
            response.raise_for_status()
            feed = feedparser.parse(response.content)
            if feed.entries:
                return feed
            last_error = RuntimeError("feed has no entries")
        except requests.RequestException as e:
            last_error = e
        if attempt < len(RETRY_DELAYS):
            print(f"  Fetch failed ({last_error}), retrying in {delay}s ({attempt}/{len(RETRY_DELAYS)})")
            time.sleep(delay)
    raise RuntimeError(f"Could not fetch {url}: {last_error}")


def _audio_enclosure(entry: Any) -> tuple[str | None, str | None, str | None]:
    """(url, type, length) of the entry's audio; an enclosure wins over a link."""
    for source in (entry.get("enclosures", []), entry.get("links", [])):
        for item in source:
            if item.get("type", "").startswith("audio/"):
                return item.get("href") or item.get("url"), item.get("type"), item.get("length")
    return None, None, None


def entries_to_episodes(podcast: PodcastConfig, entries: list[Any]) -> list[dict[str, Any]]:
    """Feed entries as episode records: numbered ones newest first, then the rest."""
    episodes = []
    for entry in entries:
        audio_url, audio_type, audio_length = _audio_enclosure(entry)
        title = entry.get("title", "")
        duration_str = entry.get("itunes_duration", "")
        episodes.append({
            "title": title,
            "episode_number": podcast.extract_episode_number(title),
            "published": entry.get("published", ""),
            "link": entry.get("link", ""),
            "audio_url": audio_url,
            "audio_type": audio_type,
            "audio_length": audio_length,
            "duration_str": duration_str,
            "duration_seconds": parse_duration(duration_str),
            "guid": entry.get("id", ""),
            "summary": (entry.get("summary") or "")[:500],
        })
    numbered = sorted(
        (e for e in episodes if e["episode_number"] is not None),
        key=lambda e: e["episode_number"],
        reverse=True,
    )
    return numbered + [e for e in episodes if e["episode_number"] is None]


def run(podcast: PodcastConfig) -> int:
    print(f"RSS: {podcast.name}")
    print(f"Fetching {podcast.rss_url}")
    feed = fetch_feed(podcast.rss_url)
    if feed.bozo:
        print(f"WARNING: feed parsed with issues: {feed.bozo_exception}", file=sys.stderr)

    episodes = entries_to_episodes(podcast, feed.entries)
    if podcast.max_episodes:
        episodes = episodes[: podcast.max_episodes]

    podcast.data_dir.mkdir(parents=True, exist_ok=True)
    podcast.episodes_file.write_text(
        json.dumps(episodes, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    with_audio = sum(1 for e in episodes if e["audio_url"])
    print(f"Saved {len(episodes)} episodes ({with_audio} with audio) to {podcast.episodes_file}")
    for episode in episodes[:3]:
        print(f"  - {episode['title']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--podcast", help="Podcast slug (default: $PODCAST or configured default)")
    args = parser.parse_args(argv)
    return run(get_podcast_config(args.podcast))


if __name__ == "__main__":
    sys.exit(main())
