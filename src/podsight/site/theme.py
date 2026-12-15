"""Site-wide presentation: per-podcast themes, routes and shared HTML helpers.

Which podcasts exist, which are public and where they are served comes from
podcasts.yaml (podsight.config). This module only holds how they look.
"""
from __future__ import annotations

import os
import re
from datetime import date, datetime
from email.utils import parsedate_to_datetime

from podsight.config import SITE_URL, podcasts

__all__ = ["SITE_URL"]

# Presentation per podcast slug.
THEMES: dict[str, dict[str, str]] = {
    "gooaye": {
        "name": "股癌 Gooaye",
        "short_name": "股癌",
        "seo_name": "股癌",
        "host": "謝孟恭 Melody Hsieh",
        "description": "用輕鬆詼諧的方式，分享投資心法與市場觀察，陪你在股海中找到方向。",
        "badge_text": "投資理財",
        "badge_icon": "trending-up",
        "episode_prefix": "EP",
        "theme": "blue",
        "css_vars": """
            --bg-primary: #0a0f1a;
            --bg-secondary: #111827;
            --bg-card: rgba(26, 111, 175, 0.08);
            --bg-card-hover: rgba(26, 111, 175, 0.12);
            --border-subtle: rgba(77, 184, 232, 0.15);
            --border-glow: rgba(77, 184, 232, 0.3);
            --text-primary: #f0f9ff;
            --text-secondary: rgba(240, 249, 255, 0.75);
            --text-muted: rgba(240, 249, 255, 0.5);
            --accent-primary: #4DB8E8;
            --accent-secondary: #1A6FAF;
            --accent-tertiary: #F5A623;
            --accent-glow: rgba(77, 184, 232, 0.4);
            --accent-gradient: linear-gradient(135deg, #1A6FAF 0%, #4DB8E8 50%, #F5A623 100%);
            --accent-bg: rgba(77, 184, 232, 0.12);
            --accent-border: rgba(77, 184, 232, 0.25);
        """,
    },
    "yutinghao": {
        "name": "游庭皓的財經皓角",
        "short_name": "財經皓角",
        "seo_name": "游庭皓",  # people search the host, not the show name
        "host": "游庭皓",
        "description": "深入淺出的財經分析，結合時事與數據，帶你看懂市場背後的邏輯。",
        "badge_text": "每日財經",
        "badge_icon": "bar-chart-2",
        "episode_prefix": "",
        "theme": "minimal",
        "css_vars": """
            --bg-primary: #0f0f0f;
            --bg-secondary: #1a1a1a;
            --bg-card: rgba(26, 26, 26, 0.8);
            --bg-card-hover: rgba(40, 40, 40, 0.9);
            --border-subtle: rgba(255, 255, 255, 0.08);
            --border-glow: rgba(255, 255, 255, 0.15);
            --text-primary: #ffffff;
            --text-secondary: rgba(255, 255, 255, 0.7);
            --text-muted: rgba(255, 255, 255, 0.4);
            --accent-primary: #ffffff;
            --accent-secondary: #e0e0e0;
            --accent-tertiary: #a0a0a0;
            --accent-glow: rgba(255, 255, 255, 0.2);
            --accent-gradient: linear-gradient(135deg, #ffffff 0%, #e0e0e0 100%);
            --accent-bg: rgba(255, 255, 255, 0.08);
            --accent-border: rgba(255, 255, 255, 0.2);
        """,
    },
    "zhaohua": {
        "name": "兆華與股惑仔",
        "short_name": "兆華",
        "seo_name": "兆華",
        "host": "兆華",
        "description": "資深市場老手與來賓對談，從產業現況聊到操作實務。",
        "badge_text": "產業對談",
        "badge_icon": "mic",
        "episode_prefix": "EP",
        "theme": "amber",
        "css_vars": """
            --bg-primary: #14100a;
            --bg-secondary: #1f1810;
            --bg-card: rgba(191, 138, 46, 0.08);
            --bg-card-hover: rgba(191, 138, 46, 0.12);
            --border-subtle: rgba(232, 178, 77, 0.15);
            --border-glow: rgba(232, 178, 77, 0.3);
            --text-primary: #fff9f0;
            --text-secondary: rgba(255, 249, 240, 0.75);
            --text-muted: rgba(255, 249, 240, 0.5);
            --accent-primary: #E8B24D;
            --accent-secondary: #BF8A2E;
            --accent-tertiary: #7FB069;
            --accent-glow: rgba(232, 178, 77, 0.4);
            --accent-gradient: linear-gradient(135deg, #BF8A2E 0%, #E8B24D 50%, #7FB069 100%);
            --accent-bg: rgba(232, 178, 77, 0.12);
            --accent-border: rgba(232, 178, 77, 0.25);
        """,
    },
}


def is_gated(podcast_id: str) -> bool:
    """Gated shows sit behind Basic Auth at the edge (public-site/middleware.js)
    and stay out of the sitemap, the stock index and analytics."""
    return not podcasts()[podcast_id].public


def route_for(podcast_id: str) -> str:
    """URL segment for a podcast. Use for URLs and output paths ONLY -
    data lookups still key on the podcast slug."""
    return podcasts()[podcast_id].site_route


# Cloudflare Web Analytics (no cookies). The token is public: it ships in every page.
CF_ANALYTICS = (
    "<script type='module' src='https://static.cloudflareinsights.com/beacon.min.js' "
    "data-cf-beacon='{\"token\": \"a0e14e16dd9046ad9baee0ba1f920b53\"}'></script>\n"
)


def analytics_for(podcast_id: str | None = None) -> str:
    """Visitor counter for the page head. Gated shows are private, so they are not counted."""
    if podcast_id and is_gated(podcast_id):
        return ""
    return CF_ANALYTICS


def robots_meta_for(podcast_id: str) -> str:
    """noindex tag for gated podcasts. Belt and braces behind the edge auth."""
    if is_gated(podcast_id):
        return '\n    <meta name="robots" content="noindex, nofollow">'
    return ""


def parse_rfc_date(date_str: str) -> str | None:
    """RFC 2822 date ("Wed, 25 Feb 2026 08:29:59 GMT") as YYYY-MM-DD."""
    if not date_str:
        return None
    try:
        return parsedate_to_datetime(date_str).strftime("%Y-%m-%d")
    except (TypeError, ValueError):
        return None


def today() -> date:
    """Build date. PODSIGHT_TODAY=YYYY-MM-DD pins it so output is reproducible."""
    pinned = os.environ.get("PODSIGHT_TODAY")
    if pinned:
        return datetime.strptime(pinned, "%Y-%m-%d").date()
    return datetime.now().date()


def get_freshness_label(date_str: str) -> tuple[str | None, str | None]:
    """(label, css_class) for a YYYY-MM-DD date within the last week, else (None, None)."""
    if not re.match(r"\d{4}-\d{2}-\d{2}", date_str or ""):
        return None, None
    try:
        days_ago = (today() - datetime.strptime(date_str, "%Y-%m-%d").date()).days
    except ValueError:
        return None, None
    if days_ago == 0:
        return "今天", "fresh-today"
    if days_ago == 1:
        return "昨天", "fresh-yesterday"
    if days_ago <= 7:
        return "本週", "fresh-week"
    return None, None


def html_escape(text: str) -> str:
    """Escape HTML special characters."""
    if not text:
        return ""
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#39;")
    )
