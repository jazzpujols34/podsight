"""Episode identity: the one place that knows how an episode is named.

An episode shows up under several spellings - a feed title, a transcript or
summary filename, a social-draft folder, a line in `.telegram_published`, a
URL slug. Every one of them parses to the same `EpisodeId`, and every spelling
the pipeline writes is rendered from it. Nothing else may regex an episode
name.

    scheme   file stem                   key          URL slug
    number   EP0640                      EP0640       0640
    date     2026_1_12_一_標題...        2026_1_12_   2026-01-12
"""
from __future__ import annotations

import datetime as dt
import json
import re
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Literal

from podsight.config import SITE_URL, IdScheme, PodcastConfig

SUMMARY_SUFFIX = "_summary.txt"

# Some feed items arrive with the publisher's own file-naming prefix glued to
# the front of the title: "2026-08-20 08-31-2026/8/20(四)貝森特護盤!...". Date
# matching is anchored at the start, so strip the prefix instead of searching:
# a date that appears LATER in a real title must never become the episode date.
_FEED_JUNK_PREFIX = re.compile(r"^\d{4}-\d{2}-\d{2}[ _]\d{2}-\d{2}-")
_NUMBER = re.compile(r"EP(\d+)", re.IGNORECASE)
_DATE_IN_STEM = re.compile(r"(\d{4})_(\d{1,2})_(\d{1,2})_")
_DATE_IN_TITLE = re.compile(r"(\d{4})/(\d{1,2})/(\d{1,2})")
_TITLE_REPAIR_WINDOW = 16
TAIWAN_TIME = dt.timezone(dt.timedelta(hours=8))


def strip_feed_junk_prefix(text: str) -> str:
    """Drop a publisher file-naming prefix from a title or filename."""
    return _FEED_JUNK_PREFIX.sub("", text or "")


@dataclass(frozen=True)
class EpisodeId:
    """A parsed episode identity. Build with `parse` or `from_feed_entry`."""

    kind: Literal["number", "date", "other"]
    number: int | None = None
    date: dt.date | None = None
    raw: str = ""

    @classmethod
    def parse(cls, scheme: IdScheme, text: str) -> EpisodeId:
        """Parse a file stem, draft folder name, tracking line or key.

        Text that does not carry an id in this scheme (for example the
        yutinghao `_市場觀察_...` specials) becomes an `other` id that only
        equals the same text.
        """
        if scheme == "number":
            match = _NUMBER.search(text)
            if match:
                return cls("number", number=int(match.group(1)))
        else:
            match = _DATE_IN_STEM.match(strip_feed_junk_prefix(text))
            date = _to_date(match) if match else None
            if date:
                return cls("date", date=date)
        return cls("other", raw=text)

    @classmethod
    def from_feed_entry(cls, podcast: PodcastConfig, entry: dict[str, Any]) -> EpisodeId | None:
        """Identity of an `episodes.json` entry, or None if it carries none."""
        if podcast.id_scheme == "number":
            number = entry.get("episode_number")
            return cls("number", number=int(number)) if number else None
        dated = _dated_title(entry)
        return cls("date", date=dated[0]) if dated else None

    @property
    def key(self) -> str:
        """Stable storage key: tracking files, pending queue, log lines."""
        if self.number is not None:
            return f"EP{self.number:04d}"
        if self.date is not None:
            return f"{self.date.year}_{self.date.month}_{self.date.day}_"
        return self.raw

    @property
    def slug(self) -> str | None:
        """URL path segment, or None for ids that get no public page."""
        if self.number is not None:
            return f"{self.number:04d}"
        if self.date is not None:
            return self.date.isoformat()
        return None

    @property
    def sort_key(self) -> tuple[int, int, str]:
        """Orders episodes oldest to newest; `other` ids sort first."""
        if self.number is not None:
            return (1, self.number, "")
        if self.date is not None:
            return (1, self.date.toordinal(), "")
        return (0, 0, self.raw)

    def __str__(self) -> str:
        return self.key


def _to_date(match: re.Match[str]) -> dt.date | None:
    try:
        return dt.date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    except ValueError:
        return None


def _dated_title(entry: dict[str, Any]) -> tuple[dt.date, str] | None:
    """(episode date, title starting at that date) for a date-based feed entry.

    The date normally opens the title. When the publisher mangles the front of
    it ("202026/12/14(一)..." on 2026-12-14, which left that episode silently
    unprocessed), a date found within the first few characters is accepted only
    if it equals the entry's publish date in Taiwan time.
    """
    title = strip_feed_junk_prefix(entry.get("title", ""))
    match = _DATE_IN_TITLE.match(title)
    if match:
        date = _to_date(match)
        return (date, title) if date else None

    match = _DATE_IN_TITLE.search(title[:_TITLE_REPAIR_WINDOW])
    date = _to_date(match) if match else None
    if match and date and date == _published_date(entry):
        return date, title[match.start():]
    return None


def _published_date(entry: dict[str, Any]) -> dt.date | None:
    try:
        published = parsedate_to_datetime(entry.get("published", ""))
    except (TypeError, ValueError):
        return None
    return published.astimezone(TAIWAN_TIME).date()


def episode_stem(path: Path) -> str:
    """File stem without the summary suffix or extension."""
    name = path.name
    if name.endswith(SUMMARY_SUFFIX):
        return name[: -len(SUMMARY_SUFFIX)]
    return path.stem


def audio_stem(podcast: PodcastConfig, entry: dict[str, Any]) -> str:
    """File stem used for an entry's audio, transcript and summary.

    Built so that `EpisodeId.parse` of the stem equals the entry's identity:
    whatever junk a publisher puts in front of a date-based title is dropped.
    """
    number = entry.get("episode_number")
    if number:
        return f"EP{int(number):04d}"
    title = entry.get("title", "")
    if podcast.id_scheme == "date":
        dated = _dated_title(entry)
        title = dated[1] if dated else title
    return "".join(c if c.isalnum() or c in " -_" else "_" for c in title)[:50]


def episode_url(podcast: PodcastConfig, eid: EpisodeId) -> str | None:
    """Public page URL of an episode, or None if it gets no page."""
    if eid.slug is None:
        return None
    return f"{SITE_URL}/{podcast.site_route}/{eid.slug}/"


def summary_path(podcast: PodcastConfig, stem: str) -> Path:
    return podcast.summary_dir / f"{stem}{SUMMARY_SUFFIX}"


# ---------------------------------------------------------------------------
# Episode state on disk
# ---------------------------------------------------------------------------

def feed_entries(podcast: PodcastConfig) -> list[dict[str, Any]]:
    """Entries of the last parsed feed (episodes.json), newest first."""
    if not podcast.episodes_file.exists():
        return []
    entries: list[dict[str, Any]] = json.loads(podcast.episodes_file.read_text(encoding="utf-8"))
    return entries


def feed_ids(podcast: PodcastConfig) -> set[EpisodeId]:
    ids = (EpisodeId.from_feed_entry(podcast, entry) for entry in feed_entries(podcast))
    return {eid for eid in ids if eid is not None}


def summary_files(podcast: PodcastConfig) -> list[Path]:
    """Every summary file, in a stable order."""
    if not podcast.summary_dir.exists():
        return []
    return sorted(podcast.summary_dir.glob(f"*{SUMMARY_SUFFIX}"))


def summaries_by_id(podcast: PodcastConfig) -> dict[EpisodeId, list[Path]]:
    """Summary files grouped by identity. More than one path is a collision."""
    grouped: dict[EpisodeId, list[Path]] = {}
    for path in summary_files(podcast):
        eid = EpisodeId.parse(podcast.id_scheme, episode_stem(path))
        grouped.setdefault(eid, []).append(path)
    return grouped


def summarized_ids(podcast: PodcastConfig) -> set[EpisodeId]:
    return set(summaries_by_id(podcast))


def transcribed_ids(podcast: PodcastConfig) -> set[EpisodeId]:
    if not podcast.transcript_dir.exists():
        return set()
    return {
        EpisodeId.parse(podcast.id_scheme, path.stem)
        for path in podcast.transcript_dir.glob("*.txt")
    }


def find_draft_dir(podcast: PodcastConfig, eid: EpisodeId) -> Path | None:
    """The social-draft folder for an episode that holds a Telegram draft."""
    if not podcast.drafts_dir.exists():
        return None
    for folder in sorted(podcast.drafts_dir.iterdir()):
        if not folder.is_dir() or not (folder / "telegram.json").exists():
            continue
        if EpisodeId.parse(podcast.id_scheme, folder.name) == eid:
            return folder
    return None


def _published_file(podcast: PodcastConfig) -> Path:
    return podcast.drafts_dir / ".telegram_published"


def published_ids(podcast: PodcastConfig) -> set[EpisodeId]:
    """Episodes already pushed to Telegram."""
    tracking = _published_file(podcast)
    if not tracking.exists():
        return set()
    lines = (line.strip() for line in tracking.read_text(encoding="utf-8").splitlines())
    return {EpisodeId.parse(podcast.id_scheme, line) for line in lines if line}


def mark_published(podcast: PodcastConfig, eid: EpisodeId) -> None:
    tracking = _published_file(podcast)
    tracking.parent.mkdir(parents=True, exist_ok=True)
    with tracking.open("a", encoding="utf-8") as f:
        f.write(f"{eid.key}\n")
