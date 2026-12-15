"""Build the static public site from the summaries on disk.

    python -m podsight.site.build            # writes public-site/

PODSIGHT_OUTPUT_DIR redirects the output and PODSIGHT_TODAY pins the build
date; with both set the output is a pure function of the data directory.
"""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from podsight.config import ROOT, PodcastConfig, podcasts, public_podcasts
from podsight.episodes import (
    EpisodeId,
    episode_stem,
    feed_entries,
    summaries_by_id,
)
from podsight.site.pages.episode import generate_episode_html
from podsight.site.pages.home import generate_homepage
from podsight.site.pages.listing import generate_listing_html
from podsight.site.pages.not_found import generate_404_page
from podsight.site.pages.stocks import generate_stock_search_page
from podsight.site.theme import SITE_URL, THEMES, is_gated, parse_rfc_date, route_for, today
from podsight.summary import parse_summary

LATEST_PER_PODCAST = 3
TITLE_MAX_CHARS = 50

EpisodeInfo = dict[str, Any]


def output_dir() -> Path:
    override = os.environ.get("PODSIGHT_OUTPUT_DIR")
    return Path(override) if override else ROOT / "public-site"


@dataclass(frozen=True)
class EpisodePage:
    """One episode page to render."""

    podcast: PodcastConfig
    eid: EpisodeId
    source: Path
    info: EpisodeInfo
    sections: dict[str, Any]

    @property
    def relative_path(self) -> Path:
        return Path(route_for(self.podcast.slug)) / str(self.eid.slug) / "index.html"


def title_from_stem(stem: str) -> str | None:
    """Episode title from a date-based stem: 2026_1_30_五_微軟暴跌近10_... -> 微軟暴跌近10 ..."""
    parts = stem.split("_")
    if len(parts) <= 4:
        return None
    title = " ".join(parts[4:]).replace("  ", " ")
    return title[:TITLE_MAX_CHARS] + "..." if len(title) > TITLE_MAX_CHARS else title


def collect_episodes(podcast: PodcastConfig) -> list[EpisodePage]:
    """Every episode of a podcast that gets a page, newest first.

    When two summaries share an identity only the first (by filename) is
    built; `podsight verify` reports the collision.
    """
    theme = THEMES[podcast.slug]
    feed = {
        eid: entry
        for entry in reversed(feed_entries(podcast))
        if (eid := EpisodeId.from_feed_entry(podcast, entry)) is not None
    }

    pages = []
    for eid, paths in summaries_by_id(podcast).items():
        if eid.slug is None:
            continue
        source = paths[0]
        sections = parse_summary(source.read_text(encoding="utf-8"))
        entry = feed.get(eid, {})

        if eid.date is not None:
            title = title_from_stem(episode_stem(source))
            date_str = eid.slug
        else:
            title = entry.get("title")
            date_str = parse_rfc_date(entry.get("published", "")) or ""
        if not title and sections["tldr"]:
            title = sections["tldr"][:TITLE_MAX_CHARS]

        info: EpisodeInfo = {
            "id": eid.slug,
            "title": title or f"{theme['episode_prefix']}{eid.slug}",
            "preview": sections["tldr"][:100] if sections["tldr"] else "",
            "date": eid.slug if eid.date is not None else "",
            "date_str": date_str,
            "podcast_id": podcast.slug,
            "link": entry.get("link", ""),
        }
        pages.append(EpisodePage(podcast, eid, source, info, sections))
    return sorted(pages, key=lambda page: page.eid.sort_key, reverse=True)


def build_stock_index(pages: list[EpisodePage]) -> dict[str, list[EpisodeInfo]]:
    """Stock name -> episodes mentioning it. /stocks/ is public, so gated
    podcasts must not surface there."""
    index: dict[str, list[EpisodeInfo]] = {}
    for page in pages:
        if is_gated(page.podcast.slug):
            continue
        for stock in page.sections.get("stocks", []):
            name = stock.get("symbol", "").split("(")[0].strip()
            if name:
                index.setdefault(name, []).append({
                    "podcast_id": page.podcast.slug,
                    "id": page.info["id"],
                    "title": page.info["title"],
                })
    return index


def latest_feed(pages_by_podcast: dict[str, list[EpisodePage]]) -> list[EpisodeInfo]:
    """Newest episodes of the public podcasts, interleaved for the homepage grid."""
    columns = [
        [page.info for page in pages_by_podcast.get(podcast.slug, [])[:LATEST_PER_PODCAST]]
        for podcast in public_podcasts()
    ]
    return [
        column[row]
        for row in range(LATEST_PER_PODCAST)
        for column in columns
        if row < len(column)
    ]


def sitemap_xml(pages_by_podcast: dict[str, list[EpisodePage]]) -> str:
    build_date = today().strftime("%Y-%m-%d")

    def url(path: str, lastmod: str, priority: str) -> str:
        return (f"  <url><loc>{SITE_URL}{path}</loc><lastmod>{lastmod}</lastmod>"
                f"<priority>{priority}</priority></url>")

    urls = [url("/", build_date, "1.0"), url("/stocks/", build_date, "0.7")]
    urls += [url(f"/{route_for(p.slug)}/", build_date, "0.8") for p in public_podcasts()]
    for podcast in public_podcasts():
        for page in pages_by_podcast.get(podcast.slug, []):
            lastmod = page.info["date_str"] or build_date
            urls.append(url(f"/{route_for(podcast.slug)}/{page.info['id']}/", lastmod, "0.9"))
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(urls)
        + "\n</urlset>"
    )


def robots_txt() -> str:
    """Keep the Disallow lines even though the edge auth already 401s crawlers:
    they are the fallback if the middleware ever fails to run."""
    disallow = "".join(
        f"Disallow: /{route_for(slug)}/\n" for slug in podcasts() if is_gated(slug)
    )
    return f"User-agent: *\nAllow: /\n{disallow}\nSitemap: {SITE_URL}/sitemap.xml\n"


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build(out: Path | None = None) -> dict[str, list[EpisodePage]]:
    """Generate the whole site into `out`. Returns the pages built per podcast."""
    out = out or output_dir()
    pages_by_podcast = {
        podcast.slug: collect_episodes(podcast)
        for podcast in podcasts().values()
        if podcast.summary_dir.exists()
    }

    for slug, pages in pages_by_podcast.items():
        infos = [page.info for page in pages]
        for i, page in enumerate(pages):
            html = generate_episode_html(
                slug, page.info["id"], page.sections, page.info,
                prev_episode=infos[i - 1] if i > 0 else None,
                next_episode=infos[i + 1] if i < len(infos) - 1 else None,
            )
            _write(out / page.relative_path, html)
        if pages:
            _write(out / route_for(slug) / "index.html", generate_listing_html(slug, infos))
        print(f"  {slug}: {len(pages)} episode pages")

    all_pages = [page for pages in pages_by_podcast.values() for page in pages]
    stock_index = build_stock_index(all_pages)
    if stock_index:
        _write(out / "stocks" / "index.html", generate_stock_search_page(stock_index))

    counts = {slug: len(pages) for slug, pages in pages_by_podcast.items()}
    _write(out / "index.html", generate_homepage(counts, latest_episodes=latest_feed(pages_by_podcast)))
    _write(out / "sitemap.xml", sitemap_xml(pages_by_podcast))
    _write(out / "404.html", generate_404_page())
    _write(out / "robots.txt", robots_txt())
    print(f"Total: {len(all_pages)} episode pages in {out}")
    return pages_by_podcast


def main() -> int:
    build()
    return 0


if __name__ == "__main__":
    sys.exit(main())
