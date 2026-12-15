"""What the pipeline decides to process, announce and refuse - on a real corpus."""
import datetime as dt
import json

from podsight.episodes import EpisodeId, find_draft_dir, mark_published, published_ids
from podsight.pipeline import download, orchestrator, telegram_push
from podsight.pipeline.isolation import Failure, attempt
from podsight.pipeline.rss import entries_to_episodes
from podsight.social.publishers.base import PublishResult


def ep(number):
    return EpisodeId("number", number=number)


def day(*ymd):
    return EpisodeId("date", date=dt.date(*ymd))


def add_feed_entry(podcast, **entry):
    entries = json.loads(podcast.episodes_file.read_text(encoding="utf-8"))
    entries.insert(0, {"audio_url": "https://example.test/audio.mp3", **entry})
    podcast.episodes_file.write_text(json.dumps(entries, ensure_ascii=False), encoding="utf-8")


def write_draft(podcast, folder_name, url):
    folder = podcast.drafts_dir / folder_name
    folder.mkdir(parents=True)
    message = f'<b>title</b>\n<a href="{url}">閱讀完整摘要</a>'
    (folder / "telegram.json").write_text(json.dumps({"message": message}), encoding="utf-8")


# ---- detection: feed vs summaries -------------------------------------------

def test_nothing_is_needed_when_every_feed_episode_has_a_summary(gooaye, yutinghao):
    assert orchestrator.episodes_needing_summary(gooaye) == set()
    assert orchestrator.episodes_needing_summary(yutinghao) == set()


def test_new_feed_episodes_are_detected(gooaye, yutinghao):
    add_feed_entry(gooaye, title="EP999 | 新的一集", episode_number=999)
    add_feed_entry(
        yutinghao,
        title="2026/12/12(六)新的一集【早晨財經速解讀】",
        episode_number=None,
        published="Sat, 12 Dec 2026 01:00:00 +0000",
    )
    assert orchestrator.episodes_needing_summary(gooaye) == {ep(999)}
    assert orchestrator.episodes_needing_summary(yutinghao) == {day(2026, 12, 12)}


def test_detection_ignores_audio_and_transcripts(gooaye):
    """Audio is not in git, so its presence must never count as 'done'."""
    add_feed_entry(gooaye, title="EP999 | 新的一集", episode_number=999)
    gooaye.audio_dir.mkdir()
    (gooaye.audio_dir / "EP0999.mp3").write_bytes(b"")
    gooaye.transcript_dir.mkdir()
    (gooaye.transcript_dir / "EP0999.txt").write_text("逐字稿", encoding="utf-8")
    assert orchestrator.episodes_needing_summary(gooaye) == {ep(999)}


def test_reuploaded_episode_is_downloaded_once(yutinghao):
    """The publisher re-uploaded 2026-12-09 with an edited title: one episode, not two."""
    for title in ("2026/12/12(六)原標題【早晨】", "2026/12/12(六)改過的標題【早晨】"):
        add_feed_entry(yutinghao, title=title, episode_number=None,
                       published="Sat, 12 Dec 2026 01:00:00 +0000")
    wanted = [e["title"] for e in download.episodes_to_download(yutinghao)]
    assert sum(title.startswith("2026/12/12") for title in wanted) == 1


def test_transcribed_episode_is_not_downloaded_again(gooaye):
    add_feed_entry(gooaye, title="EP999 | 新的一集", episode_number=999)
    gooaye.transcript_dir.mkdir()
    (gooaye.transcript_dir / "EP0999.txt").write_text("逐字稿", encoding="utf-8")
    numbers = [e["episode_number"] for e in download.episodes_to_download(gooaye)]
    assert 999 not in numbers


# ---- Telegram queue ----------------------------------------------------------

def test_published_ids_accept_keys_and_legacy_folder_names(yutinghao):
    yutinghao.drafts_dir.mkdir()
    (yutinghao.drafts_dir / ".telegram_published").write_text(
        "2026_12_10_\n2026_12_11_五_輝達跌回原形 老黃救不了股價\n", encoding="utf-8"
    )
    assert published_ids(yutinghao) == {day(2026, 12, 10), day(2026, 12, 11)}


def test_queue_prefers_new_summaries_and_skips_pageless_specials(yutinghao):
    special = EpisodeId.parse("date", "_市場觀察_2026 台灣人如何迎接 少子化海嘯_")
    assert orchestrator.telegram_queue(yutinghao, {day(2026, 12, 11), special}) == [day(2026, 12, 11)]


def test_queue_falls_back_to_unpublished_backlog_oldest_first(yutinghao):
    assert orchestrator.telegram_queue(yutinghao, set()) == [day(2026, 12, 10), day(2026, 12, 11)]
    mark_published(yutinghao, day(2026, 12, 10))
    assert orchestrator.telegram_queue(yutinghao, set()) == [day(2026, 12, 11)]


def test_non_public_podcast_is_never_queued(zhaohua):
    assert not zhaohua.public
    assert orchestrator.telegram_queue(zhaohua, {ep(1244)}) == []


def test_pending_file_leaves_out_blocked_episodes(gooaye, corpus):
    run = orchestrator.PodcastRun(gooaye, pending_telegram=[ep(688), ep(694)])
    assert orchestrator.save_pending_telegram([run], blocked={("gooaye", ep(694))}) == 1
    assert json.loads(orchestrator.pending_file().read_text(encoding="utf-8")) == [
        {"podcast": "gooaye", "episode_id": "EP0688"}
    ]
    assert orchestrator.save_pending_telegram([run], blocked={("gooaye", ep(688)), ("gooaye", ep(694))}) == 0
    assert not orchestrator.pending_file().exists()


# ---- Telegram push -----------------------------------------------------------

class FakePublisher:
    def __init__(self, success=True):
        self.success = success
        self.sent = []

    def publish(self, draft):
        self.sent.append(draft)
        return PublishResult(
            success=self.success, platform="telegram", post_ids=[], error=None if self.success else "boom"
        )


def test_draft_folder_is_found_by_identity_not_by_name(yutinghao):
    write_draft(yutinghao, "2026_12_1_二_標題", "https://podsight.tw/yutinghao/2026-12-01/")
    write_draft(yutinghao, "2026_12_11_五_標題", "https://podsight.tw/yutinghao/2026-12-11/")
    assert find_draft_dir(yutinghao, day(2026, 12, 11)).name == "2026_12_11_五_標題"
    assert find_draft_dir(yutinghao, day(2026, 12, 1)).name == "2026_12_1_二_標題"
    assert find_draft_dir(yutinghao, day(2026, 12, 2)) is None


def test_push_marks_published_only_after_telegram_accepts(gooaye, monkeypatch):
    url = "https://podsight.tw/gooaye/0688/"
    write_draft(gooaye, "EP0688", url)
    monkeypatch.setattr(telegram_push, "verify_url_live", lambda url, max_retries=5: True)

    assert telegram_push.push_episode(gooaye, ep(688), FakePublisher(success=False), 1) == "failed"
    assert ep(688) not in published_ids(gooaye)

    publisher = FakePublisher()
    assert telegram_push.push_episode(gooaye, ep(688), publisher, 1) == "pushed"
    assert ep(688) in published_ids(gooaye)
    assert telegram_push.push_episode(gooaye, ep(688), publisher, 1) == "skipped"
    assert len(publisher.sent) == 1


def test_push_refuses_when_the_page_is_not_live(gooaye, monkeypatch):
    """Rule: never announce a link that 404s."""
    write_draft(gooaye, "EP0688", "https://podsight.tw/gooaye/0688/")
    monkeypatch.setattr(telegram_push, "verify_url_live", lambda url, max_retries=5: False)
    publisher = FakePublisher()
    assert telegram_push.push_episode(gooaye, ep(688), publisher, 1) == "failed"
    assert publisher.sent == []
    assert ep(688) not in published_ids(gooaye)


def test_push_without_a_draft_or_link_fails(gooaye, monkeypatch):
    monkeypatch.setattr(telegram_push, "verify_url_live", lambda url, max_retries=5: True)
    assert telegram_push.push_episode(gooaye, ep(688), FakePublisher(), 1) == "failed"
    folder = gooaye.drafts_dir / "EP0694"
    folder.mkdir(parents=True)
    (folder / "telegram.json").write_text(json.dumps({"message": "no link here"}), encoding="utf-8")
    assert telegram_push.push_episode(gooaye, ep(694), FakePublisher(), 1) == "failed"


def test_batch_checks_every_url_and_exits_non_zero_on_any_failure(gooaye, corpus, monkeypatch):
    """The old batch verified only the first URL of the run."""
    write_draft(gooaye, "EP0688", "https://podsight.tw/gooaye/0688/")
    write_draft(gooaye, "EP0694", "https://podsight.tw/gooaye/0694/")
    orchestrator.pending_file().write_text(json.dumps([
        {"podcast": "gooaye", "episode_id": "EP0688"},
        {"podcast": "gooaye", "episode_id": "EP0694"},
        {"podcast": "zhaohua", "episode_id": "EP1244"},
    ]), encoding="utf-8")
    checked = []

    def only_688_is_live(url, max_retries=5):
        checked.append(url)
        return url.endswith("/0688/")

    publisher = FakePublisher()
    monkeypatch.setattr(telegram_push, "verify_url_live", only_688_is_live)
    monkeypatch.setattr(telegram_push, "TelegramPublisher", lambda: publisher)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "test-token")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "test-chat")

    assert telegram_push.run() == 1
    assert checked == ["https://podsight.tw/gooaye/0688/", "https://podsight.tw/gooaye/0694/"]
    assert published_ids(gooaye) == {ep(688)}
    assert len(publisher.sent) == 1
    assert not orchestrator.pending_file().exists()


# ---- small pieces ------------------------------------------------------------

def test_attempt_returns_the_value_or_a_failure():
    assert attempt("ok", int, "3") == 3
    failure = attempt("bad", int, "x")
    assert isinstance(failure, Failure)
    assert failure.label == "bad"
    assert isinstance(failure.error, ValueError)


def test_feed_entries_become_episode_records(gooaye):
    entries = [
        {"title": "EP700 | 較舊", "enclosures": [{"type": "audio/mpeg", "href": "https://a.test/700.mp3"}]},
        {"title": "EP701 | 較新", "links": [{"type": "text/html", "href": "https://a.test/page"},
                                           {"type": "audio/mpeg", "href": "https://a.test/701.mp3"}]},
        {"title": "預告", "links": []},
    ]
    episodes = entries_to_episodes(gooaye, entries)
    assert [e["episode_number"] for e in episodes] == [701, 700, None]
    assert [e["audio_url"] for e in episodes] == ["https://a.test/701.mp3", "https://a.test/700.mp3", None]
