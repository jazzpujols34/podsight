"""Prompt rendering and transcript normalisation."""
import pytest
from hypothesis import given
from hypothesis import strategies as st

from podsight.config import get_podcast_config
from podsight.pipeline.summarize import build_prompt
from podsight.text import normalize_transcript_text

TRANSCRIPT = "這是逐字稿 {curly} 內容"


@pytest.mark.parametrize("slug", ["gooaye", "yutinghao", "zhaohua"])
def test_custom_prompt_renders_with_the_transcript_and_no_placeholders_left(slug, corpus):
    podcast = get_podcast_config(slug)
    prompt = build_prompt(podcast, TRANSCRIPT)
    assert TRANSCRIPT in prompt
    assert podcast.host in prompt
    for placeholder in ("{transcript}", "{podcast_name}", "{host}", "{episode_number}"):
        assert placeholder not in prompt
    # Every show's prompt must ask for the two sections the gate requires.
    assert "一句話總結" in prompt
    assert "主要討論話題" in prompt


def test_malformed_custom_prompt_fails_instead_of_falling_back(gooaye):
    gooaye.custom_prompt_file.write_text("摘要 {transcript} 和 {unknown_field}", encoding="utf-8")
    with pytest.raises(ValueError, match="Malformed prompt template for gooaye"):
        build_prompt(gooaye, TRANSCRIPT)


def test_default_prompt_is_used_without_a_custom_one(gooaye):
    gooaye.custom_prompt_file.unlink()
    assert TRANSCRIPT in build_prompt(gooaye, TRANSCRIPT)


SIMPLIFIED = "这个礼拜台积电的营收创历史新高"
TRADITIONAL = "我上週去峇里島，住在村裡的民宿"


def test_simplified_line_is_converted():
    converted = normalize_transcript_text(SIMPLIFIED)
    assert "這個" in converted
    assert "營收創歷史新高" in converted


def test_traditional_line_is_left_alone():
    """A blind s2twp pass rewrote 峇里島 to 峇裡島."""
    assert normalize_transcript_text(TRADITIONAL) == TRADITIONAL


@given(st.lists(st.sampled_from([SIMPLIFIED, TRADITIONAL, "", "NVIDIA 800V roadmap", "輝達財報優於預期"]), max_size=6))
def test_normalising_twice_changes_nothing_more(lines):
    """A backfill that never converges keeps rewriting the same files."""
    once = normalize_transcript_text("\n".join(lines))
    assert normalize_transcript_text(once) == once
