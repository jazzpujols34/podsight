"""Publisher file-naming prefixes must not blank an episode's date.

2026-08-21: the yutinghao feed delivered
    "2026-08-20 08-31-2026/8/20(四)貝森特護盤!..."
- their SoundCloud filename glued to the front of the real title. Every date
matcher is anchored at the start, so the prefix left the episode without an
id: podsight.tw/yutinghao/2026-08-20/ was never generated (404) and the
Telegram push aborted with exit 1.
"""
import datetime as dt

from podsight.episodes import EpisodeId, strip_feed_junk_prefix
from podsight.site.build import title_from_stem

BROKEN = "2026-08-20 08-31-2026_8_20_四_貝森特護盤_美債有救了_巨頭燒錢換市佔 利"
CLEAN = "2026_8_21_五_巨頭搶錢 誰來接美債_AI是革命or下一場債務危機__早晨財經速解讀_"


def test_broken_stem_still_yields_its_date():
    assert EpisodeId.parse("date", BROKEN).slug == "2026-08-20"


def test_clean_stem_is_unchanged():
    assert EpisodeId.parse("date", CLEAN).slug == "2026-08-21"


def test_strip_only_removes_the_publisher_prefix():
    assert strip_feed_junk_prefix(BROKEN).startswith("2026_8_20_")
    assert strip_feed_junk_prefix(CLEAN) == CLEAN


def test_a_date_later_in_the_title_is_not_mistaken_for_the_episode_date():
    """Why we strip rather than search."""
    assert EpisodeId.parse("date", "美股展望_2026_1_1_回顧").slug is None


def test_broken_stem_sorts_by_its_real_date():
    assert EpisodeId.parse("date", BROKEN).date == dt.date(2026, 8, 20)


def test_broken_feed_title_matches_its_summary_stem():
    from podsight.config import get_podcast_config

    entry = {"title": "2026-08-20 08-31-2026/8/20(四)貝森特護盤!美債有救了?"}
    assert EpisodeId.from_feed_entry(get_podcast_config("yutinghao"), entry) == EpisodeId.parse("date", BROKEN)


def test_title_extraction_survives_the_prefix():
    title = title_from_stem(BROKEN)
    assert title and "貝森特護盤" in title
