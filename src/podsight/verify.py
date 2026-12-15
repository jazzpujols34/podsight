"""Offline checks that the data on disk and the generated site agree.

    podsight verify                # check data/ against public-site/
    podsight verify --rebuild      # also build twice into a scratch dir and diff

Needs no API keys and no network. The pipeline runs `check_all` before it
queues anything for Telegram; an episode with a problem is not announced.

A failure here means the data or the generator is wrong. Fix that - never
allowlist an episode.
"""
from __future__ import annotations

import filecmp
import json
import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path

from podsight.config import SITE_URL, PodcastConfig, podcasts
from podsight.episodes import (
    EpisodeId,
    episode_url,
    find_draft_dir,
    published_ids,
    summaries_by_id,
)
from podsight.site import build as site_build
from podsight.summary import parse_summary

_HREF = re.compile(r'href="(https://[^"]+)"')
_SITEMAP_LOC = re.compile(r"<loc>([^<]+)</loc>")
PINNED_BUILD_DATE = "2026-01-01"


@dataclass(frozen=True)
class Problem:
    """One broken invariant. `episode` is set when a single episode is at fault."""

    podcast: str | None
    episode: EpisodeId | None
    message: str

    def __str__(self) -> str:
        where = " ".join(str(part) for part in (self.podcast, self.episode) if part)
        return f"{where}: {self.message}" if where else self.message


def check_summaries(podcast: PodcastConfig) -> list[Problem]:
    """Each episode has exactly one summary, and it parses into a real page."""
    problems = []
    for eid, paths in summaries_by_id(podcast).items():
        if len(paths) > 1:
            names = ", ".join(path.name for path in paths)
            problems.append(Problem(podcast.slug, eid, f"{len(paths)} summaries share one identity: {names}"))
        if eid.slug is None:
            continue
        sections = parse_summary(paths[0].read_text(encoding="utf-8"))
        if not sections["tldr"]:
            problems.append(Problem(podcast.slug, eid, "summary has no 一句話總結"))
        if not sections["topics"]:
            problems.append(Problem(podcast.slug, eid, "summary yields no topics"))
    return problems


def check_telegram_drafts(podcast: PodcastConfig) -> list[Problem]:
    """Every episode still to be announced has a draft linking to its own page."""
    if not podcast.public:
        return []
    problems = []
    for eid in set(summaries_by_id(podcast)) - published_ids(podcast):
        expected = episode_url(podcast, eid)
        if expected is None:
            continue
        folder = find_draft_dir(podcast, eid)
        if folder is None:
            problems.append(Problem(podcast.slug, eid, "no Telegram draft"))
            continue
        message = json.loads((folder / "telegram.json").read_text(encoding="utf-8")).get("message", "")
        match = _HREF.search(message)
        if not match or match.group(1) != expected:
            found = match.group(1) if match else "no link"
            problems.append(Problem(podcast.slug, eid, f"Telegram draft links to {found}, expected {expected}"))
    return problems


def check_site(out: Path) -> list[Problem]:
    """Every episode has its page, and the sitemap lists exactly the public pages."""
    problems = []
    expected_urls = {f"{SITE_URL}/", f"{SITE_URL}/stocks/"}
    for podcast in podcasts().values():
        if podcast.public:
            expected_urls.add(f"{SITE_URL}/{podcast.site_route}/")
        for eid in summaries_by_id(podcast):
            url = episode_url(podcast, eid)
            if url is None:
                continue
            if not (out / podcast.site_route / str(eid.slug) / "index.html").exists():
                problems.append(Problem(podcast.slug, eid, f"page missing from {out.name}/"))
            if podcast.public:
                expected_urls.add(url)

    sitemap = out / "sitemap.xml"
    if not sitemap.exists():
        return [*problems, Problem(None, None, "sitemap.xml missing")]
    listed = set(_SITEMAP_LOC.findall(sitemap.read_text(encoding="utf-8")))
    for url in sorted(listed - expected_urls):
        problems.append(Problem(None, None, f"sitemap lists {url}, which is not a public page"))
    for url in sorted(expected_urls - listed):
        problems.append(Problem(None, None, f"sitemap is missing {url}"))

    robots = (out / "robots.txt").read_text(encoding="utf-8") if (out / "robots.txt").exists() else ""
    for podcast in podcasts().values():
        if not podcast.public and f"Disallow: /{podcast.site_route}/" not in robots:
            problems.append(Problem(podcast.slug, None, "robots.txt does not disallow the gated route"))
    return problems


def check_all(out: Path | None = None) -> list[Problem]:
    """Every data and site invariant, against the given (or default) site directory."""
    problems = []
    for podcast in podcasts().values():
        problems += check_summaries(podcast)
        problems += check_telegram_drafts(podcast)
    return problems + check_site(out or site_build.output_dir())


def _differing_files(a: Path, b: Path) -> list[str]:
    comparison = filecmp.dircmp(a, b)
    differing = [*comparison.diff_files, *comparison.left_only, *comparison.right_only]
    for name in comparison.common_dirs:
        differing += [f"{name}/{path}" for path in _differing_files(a / name, b / name)]
    return differing


def check_rebuild() -> list[Problem]:
    """Build the site twice from scratch: it must check out and be reproducible."""
    previous = os.environ.get("PODSIGHT_TODAY")
    os.environ["PODSIGHT_TODAY"] = previous or PINNED_BUILD_DATE
    try:
        with tempfile.TemporaryDirectory() as scratch:
            first, second = Path(scratch) / "a", Path(scratch) / "b"
            site_build.build(first)
            site_build.build(second)
            problems = check_site(first)
            differing = _differing_files(first, second)
            if differing:
                problems.append(Problem(
                    None, None, f"site build is not deterministic: {len(differing)} file(s) differ, "
                    f"e.g. {differing[0]}"))
            return problems
    finally:
        if previous is None:
            del os.environ["PODSIGHT_TODAY"]


def run(rebuild: bool = False) -> int:
    problems = check_all()
    if rebuild:
        problems += check_rebuild()
    for problem in problems:
        print(f"FAIL {problem}")
    print(f"verify: {len(problems)} problem(s)")
    return 1 if problems else 0
