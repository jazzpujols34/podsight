"""EpisodeId: every place an episode is named must resolve to one identity."""
import datetime as dt
from email.utils import format_datetime

from hypothesis import given
from hypothesis import strategies as st

from podsight.config import get_podcast_config
from podsight.episodes import TAIWAN_TIME, EpisodeId, audio_stem, episode_url

numbers = st.integers(min_value=1, max_value=9999)
dates = st.dates(min_value=dt.date(2020, 1, 1), max_value=dt.date(2099, 12, 31))
# Title text as a publisher might write it; the date is prepended by the tests.
title_text = st.text(
    alphabet=st.characters(categories=("L", "N", "P", "Zs"), exclude_characters="/"),
    max_size=40,
)
WEEKDAYS = "一二三四五六日"


def dated_entry(date, text, title=None):
    published = dt.datetime.combine(date, dt.time(8, 30), tzinfo=TAIWAN_TIME)
    default_title = f"{date.year}/{date.month}/{date.day}({WEEKDAYS[date.weekday()]}){text}"
    return {"title": title or default_title, "published": format_datetime(published)}


@given(numbers)
def test_number_key_and_slug_round_trip(number):
    eid = EpisodeId("number", number=number)
    assert EpisodeId.parse("number", eid.key) == eid
    assert EpisodeId.parse("number", f"{eid.key}_summary") == eid
    assert eid.slug == f"{number:04d}"


@given(dates)
def test_date_key_round_trips(date):
    eid = EpisodeId("date", date=date)
    assert EpisodeId.parse("date", eid.key) == eid
    assert eid.slug == date.isoformat()


@given(dates, dates)
def test_distinct_dates_never_share_a_key_or_slug(a, b):
    """Prefix matching once treated 2026_12_1_ and 2026_12_11_ as one episode."""
    one, other = EpisodeId("date", date=a), EpisodeId("date", date=b)
    assert (one.key == other.key) == (a == b)
    assert (one.slug == other.slug) == (a == b)
    assert one.key.startswith(other.key) == (a == b)


@given(numbers, numbers)
def test_sort_key_orders_numbers(a, b):
    one, other = EpisodeId("number", number=a), EpisodeId("number", number=b)
    assert (one.sort_key < other.sort_key) == (a < b)


@given(dates, title_text)
def test_feed_entry_and_its_file_stem_agree(date, text):
    """What detection sees in the feed is what the files on disk parse back to."""
    podcast = get_podcast_config("yutinghao")
    entry = dated_entry(date, text)
    eid = EpisodeId.from_feed_entry(podcast, entry)
    assert eid == EpisodeId("date", date=date)
    assert EpisodeId.parse("date", audio_stem(podcast, entry)) == eid


@given(dates, title_text, st.sampled_from(["20", "2", "0", "x"]))
def test_mangled_title_is_repaired_from_the_publish_date(date, text, junk):
    """2026-12-14 was published as '202026/12/14(一)...' and went unprocessed."""
    podcast = get_podcast_config("yutinghao")
    entry = dated_entry(date, text)
    entry["title"] = junk + entry["title"]
    eid = EpisodeId.from_feed_entry(podcast, entry)
    assert eid == EpisodeId("date", date=date)
    assert EpisodeId.parse("date", audio_stem(podcast, entry)) == eid


def test_mangled_title_is_not_guessed_without_a_matching_publish_date():
    podcast = get_podcast_config("yutinghao")
    entry = dated_entry(dt.date(2026, 12, 14), "標題")
    entry["title"] = "特別企劃 2026/1/5 回顧"
    assert EpisodeId.from_feed_entry(podcast, entry) is None


def test_publisher_filename_prefix_is_ignored():
    stem = "2026-01-20 10-27-2026_1_20_二_標題"
    assert EpisodeId.parse("date", stem) == EpisodeId("date", date=dt.date(2026, 1, 20))


def test_special_without_a_date_has_an_identity_but_no_page():
    podcast = get_podcast_config("yutinghao")
    eid = EpisodeId.parse("date", "_市場觀察_2026 台灣人如何迎接 少子化海嘯_")
    assert eid.kind == "other"
    assert eid.slug is None
    assert episode_url(podcast, eid) is None
    assert eid == EpisodeId.parse("date", eid.key)


def test_impossible_date_is_not_a_date():
    assert EpisodeId.parse("date", "2026_13_40_標題").kind == "other"


def test_episode_urls():
    gooaye = get_podcast_config("gooaye")
    yutinghao = get_podcast_config("yutinghao")
    zhaohua = get_podcast_config("zhaohua")
    assert episode_url(gooaye, EpisodeId.parse("number", "EP0640")) == "https://podsight.tw/gooaye/0640/"
    assert (
        episode_url(yutinghao, EpisodeId.parse("date", "2026_1_12_一_標題"))
        == "https://podsight.tw/yutinghao/2026-01-12/"
    )
    # zhaohua is not public: its pages live under the gated route.
    assert episode_url(zhaohua, EpisodeId.parse("number", "EP1044")) == "https://podsight.tw/admin/1044/"
