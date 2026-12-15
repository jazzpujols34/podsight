"""`podsight verify` must fail when the corpus or site is broken - and pass when it is not.

Each test seeds one real failure into a clean corpus. If verify ever stops
noticing one of these, the pipeline would go back to publishing it quietly.
"""
import json

import pytest

from podsight import verify
from podsight.episodes import EpisodeId, mark_published
from podsight.pipeline.summarize import SummaryRejectedError, generate_valid_summary
from podsight.site import build as site_build


@pytest.fixture
def site(corpus, tmp_path, monkeypatch):
    """The fixture corpus built into a scratch site, with every public episode announced."""
    monkeypatch.setenv("PODSIGHT_TODAY", "2026-12-15")
    out = tmp_path / "site"
    site_build.build(out)
    return out


def announce_everything():
    for podcast in verify.podcasts().values():
        for eid in verify.summaries_by_id(podcast):
            mark_published(podcast, eid)


def messages(problems):
    return [problem.message for problem in problems]


def test_clean_corpus_and_site_have_no_problems(site):
    announce_everything()
    assert verify.check_all(site) == []


def test_site_has_a_page_per_episode_and_gated_show_is_hidden(site):
    assert (site / "gooaye" / "0688" / "index.html").exists()
    assert (site / "yutinghao" / "2026-12-11" / "index.html").exists()
    assert (site / "admin" / "1244" / "index.html").exists()
    sitemap = (site / "sitemap.xml").read_text(encoding="utf-8")
    assert "https://podsight.tw/gooaye/0688/" in sitemap
    assert "/admin/" not in sitemap
    assert "Disallow: /admin/" in (site / "robots.txt").read_text(encoding="utf-8")
    assert 'name="robots" content="noindex' in (site / "admin" / "1244" / "index.html").read_text(encoding="utf-8")


def test_build_is_reproducible(corpus):
    assert verify.check_rebuild() == []


def test_summary_without_topics_is_reported(gooaye):
    path = gooaye.summary_dir / "EP0688_summary.txt"
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("主要討論話題", "主要话题"), encoding="utf-8")
    problems = verify.check_summaries(gooaye)
    assert [(p.episode, p.message) for p in problems] == [
        (EpisodeId("number", number=688), "summary has no topics under 主要討論話題")
    ]


def test_summary_without_tldr_is_reported(zhaohua):
    """zhaohua EP1161 shipped with a Simplified heading and no TLDR on the page."""
    path = zhaohua.summary_dir / "EP1244_summary.txt"
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("一句話總結", "一句话总结"), encoding="utf-8")
    assert messages(verify.check_summaries(zhaohua)) == ["summary has no 一句話總結"]


def test_two_summaries_for_one_episode_are_reported(yutinghao):
    """yutinghao 2026-12-09 was summarised twice and the page flipped between them."""
    original = next(yutinghao.summary_dir.glob("2026_12_11_*"))
    (yutinghao.summary_dir / "2026_12_11_五_改過的標題_summary.txt").write_text(
        original.read_text(encoding="utf-8"), encoding="utf-8"
    )
    assert any("2 summaries share one identity" in m for m in messages(verify.check_summaries(yutinghao)))


def test_unannounced_episode_needs_a_draft_linking_to_its_own_page(gooaye):
    mark_published(gooaye, EpisodeId("number", number=694))
    assert messages(verify.check_telegram_drafts(gooaye)) == ["no Telegram draft"]

    folder = gooaye.drafts_dir / "EP0688"
    folder.mkdir()
    draft = folder / "telegram.json"
    draft.write_text(json.dumps({"message": '<a href="https://podsight.tw/gooaye/0694/">x</a>'}), encoding="utf-8")
    assert messages(verify.check_telegram_drafts(gooaye)) == [
        "Telegram draft links to https://podsight.tw/gooaye/0694/, expected https://podsight.tw/gooaye/0688/"
    ]

    draft.write_text(json.dumps({"message": '<a href="https://podsight.tw/gooaye/0688/">x</a>'}), encoding="utf-8")
    assert verify.check_telegram_drafts(gooaye) == []


def test_missing_page_is_reported(site):
    (site / "gooaye" / "0688" / "index.html").unlink()
    assert "page missing from site/" in messages(verify.check_site(site))


def test_sitemap_listing_a_gated_page_is_reported(site):
    sitemap = site / "sitemap.xml"
    leaked = "<url><loc>https://podsight.tw/admin/1244/</loc></url>\n</urlset>"
    sitemap.write_text(sitemap.read_text(encoding="utf-8").replace("</urlset>", leaked), encoding="utf-8")
    assert messages(verify.check_site(site)) == [
        "sitemap lists https://podsight.tw/admin/1244/, which is not a public page"
    ]


def test_robots_not_hiding_the_gated_route_is_reported(site):
    (site / "robots.txt").write_text("User-agent: *\nAllow: /\n", encoding="utf-8")
    assert messages(verify.check_site(site)) == ["robots.txt does not disallow the gated route"]


# ---- the same rule, applied before a summary is written ----------------------

GOOD = "### 一句話總結\n一句話。\n\n### 主要討論話題\n- **話題**\n  內文內文內文。\n"


def test_valid_summary_is_accepted_first_time():
    calls = []
    assert generate_valid_summary(lambda: calls.append(1) or GOOD) == GOOD
    assert len(calls) == 1


def test_broken_summary_is_retried_then_accepted():
    outputs = iter(["抱歉，我無法處理這份逐字稿。", GOOD])
    assert generate_valid_summary(lambda: next(outputs)) == GOOD


def test_persistently_broken_summary_is_rejected():
    with pytest.raises(SummaryRejectedError, match="no 一句話總結; no topics"):
        generate_valid_summary(lambda: "### 重點\n沒有任何規定的段落。")
