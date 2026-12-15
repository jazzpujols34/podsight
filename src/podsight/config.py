"""Project paths and podcast configuration (single source: podcasts.yaml)."""
from __future__ import annotations

import os
import re
from functools import cache
from pathlib import Path
from typing import Literal

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict

# Repo root holds podcasts.yaml, data/, ui/ and public-site/. PODSIGHT_ROOT and
# PODSIGHT_DATA_DIR let tests and `podsight verify` run against a scratch tree.
ROOT = Path(os.environ.get("PODSIGHT_ROOT") or Path(__file__).resolve().parents[2])
DATA_DIR = Path(os.environ.get("PODSIGHT_DATA_DIR") or ROOT / "data")
PODCASTS_FILE = ROOT / "podcasts.yaml"
UI_DIR = ROOT / "ui"
SITE_URL = "https://podsight.tw"

load_dotenv(ROOT / ".env")

IdScheme = Literal["number", "date"]


class PodcastConfig(BaseModel):
    """One podcast from podcasts.yaml."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    slug: str
    name: str
    host: str
    rss_url: str
    id_scheme: IdScheme
    # public: on the open site, in the sitemap, pushed to Telegram.
    # Non-public shows are still processed and served from a gated route.
    public: bool
    route: str | None = None
    language: str = "zh"
    episode_start: int | None = None
    episode_end: int | None = None
    episode_pattern: str | None = None
    max_episodes: int | None = None

    @property
    def data_dir(self) -> Path:
        return DATA_DIR / self.slug

    @property
    def audio_dir(self) -> Path:
        return self.data_dir / "audio"

    @property
    def transcript_dir(self) -> Path:
        return self.data_dir / "transcripts"

    @property
    def summary_dir(self) -> Path:
        return self.data_dir / "summaries"

    @property
    def index_dir(self) -> Path:
        return self.data_dir / "index"

    @property
    def drafts_dir(self) -> Path:
        return self.data_dir / "social_drafts"

    @property
    def episodes_file(self) -> Path:
        return self.data_dir / "episodes.json"

    @property
    def custom_prompt_file(self) -> Path:
        return self.data_dir / "custom_prompt.txt"

    @property
    def site_route(self) -> str:
        """URL segment on the public site. Gated shows override it."""
        return self.route or self.slug

    def extract_episode_number(self, title: str) -> int | None:
        """Episode number from a feed title, using the podcast's pattern."""
        if not self.episode_pattern:
            return None
        match = re.search(self.episode_pattern, title, re.IGNORECASE)
        if not match:
            return None
        try:
            return int(match.group(1))
        except (ValueError, IndexError):
            return None


class WhisperConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    model: str
    language: str = "zh"
    provider: str = "groq"


class DownloadConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    workers: int = 4
    retry: int = 3


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    podcasts: dict[str, PodcastConfig]
    default: str
    whisper: WhisperConfig
    download: DownloadConfig = DownloadConfig()


@cache
def settings() -> Settings:
    """Parsed podcasts.yaml. Raises on a missing or malformed file."""
    raw = yaml.safe_load(PODCASTS_FILE.read_text(encoding="utf-8"))
    for slug, entry in raw["podcasts"].items():
        entry.setdefault("slug", slug)
    return Settings.model_validate(raw)


def podcasts() -> dict[str, PodcastConfig]:
    """Every configured podcast, in podcasts.yaml order."""
    return settings().podcasts


def public_podcasts() -> list[PodcastConfig]:
    return [p for p in podcasts().values() if p.public]


def get_podcast_config(slug: str | None = None) -> PodcastConfig:
    """Podcast by slug; falls back to $PODCAST, then the configured default."""
    slug = slug or os.environ.get("PODCAST") or settings().default
    try:
        return podcasts()[slug]
    except KeyError:
        available = ", ".join(podcasts())
        raise ValueError(f"Unknown podcast: {slug}. Available: {available}") from None


def parse_episode_range(range_str: str) -> tuple[int, int]:
    """Parse '620' or '620-625' into an inclusive (start, end) pair."""
    if "-" in range_str:
        start, end = range_str.split("-", 1)
        return int(start), int(end)
    number = int(range_str)
    return number, number


WHISPER_DEVICE = "cpu"  # mps is not supported by ctranslate2


def whisper_provider() -> str:
    return os.environ.get("WHISPER_PROVIDER") or settings().whisper.provider
