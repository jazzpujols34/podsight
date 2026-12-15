"""Split the 主要討論話題 section of a summary into topics.

Summaries are LLM-written markdown and the layout of this section has drifted
over time, but every layout seen so far has one thing in common: topics are
introduced by the *outermost* kind of title line present in the section, and
everything up to the next such line belongs to that topic.

Title kinds, outermost first:

    #### 1. Title          sub-heading
    **1. Title**           numbered bold line
    1. **Title** ...       numbered item with a bold title
    - **Title** ...        flush-left bullet (bold or plain)
    - Title

Both the site and the social formatters read topics through this module, so
a page and its Telegram preview can never disagree about what the topics are.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

_SECTION_START = re.compile(r"^\s*(?:#{1,3}\s*)?\**\s*主要討論話題")
_SECTION_END = re.compile(r"^(?:###(?!#)|-{3,}\s*$)")

_ORDINAL = r"\d+\s*[.、]\s*"
_HEADING_KINDS: tuple[re.Pattern[str], ...] = (
    re.compile(rf"^####\s*(?:{_ORDINAL})?(?P<rest>.+)$"),
    re.compile(rf"^(?P<rest>\*\*\s*{_ORDINAL}.+)$"),
    re.compile(rf"^{_ORDINAL}(?P<rest>\*\*.+)$"),
    re.compile(r"^[-*•]\s+(?P<rest>.+)$"),
)

_BOLD_LEAD = re.compile(r"^\*\*(?P<bold>.+?)\*\*(?P<after>.*)$")
_LABEL = re.compile(r"^話題名稱\s*[：:]\s*")
_SEPARATORS = " \t：:—–-"
# Per-topic fields the prompts ask for. A summary that lists only these, with
# no topic titles above them, has no topics: the write-time gate rejects it
# instead of publishing a topic called 相關標的.
_FIELD_LABELS = frozenset({
    "詳細說明", "市場背景", "市場背景與影響", "市場影響", "投資啟示", "相關標的",
    "MK的觀點", "MK的觀點與推論", "MK點名的清單", "市場認為",
})


@dataclass(frozen=True)
class Topic:
    title: str
    body: str  # raw markdown, may be empty


def topics_section(summary: str) -> list[str] | None:
    """Lines of the topics section, or None when the summary has none."""
    lines: list[str] = []
    inside = False
    for line in summary.split("\n"):
        if not inside:
            inside = bool(_SECTION_START.match(line))
            continue
        if _SECTION_END.match(line):
            break
        lines.append(line)
    return lines if inside else None


def _is_flush_left(line: str) -> bool:
    return bool(line) and not line[0].isspace()


def _heading_kind(lines: list[str]) -> re.Pattern[str] | None:
    for kind in _HEADING_KINDS:
        if any(_is_flush_left(line) and kind.match(line) for line in lines):
            return kind
    return None


def _split_heading(rest: str) -> tuple[str, str]:
    """Split a heading line (marker removed) into (title, inline body)."""
    rest = rest.strip()
    bold = _BOLD_LEAD.match(rest)
    title, after = (bold["bold"], bold["after"]) if bold else (rest, "")
    title = _LABEL.sub("", re.sub(rf"^{_ORDINAL}", "", title.strip())).strip(_SEPARATORS)
    after = after.strip(_SEPARATORS)
    if not title:
        # `**話題名稱：** Real title` puts the label in bold and the title after it.
        return after.replace("*", "").strip(_SEPARATORS), ""
    return title.replace("*", "").strip(), after


def split_topics(summary: str) -> list[Topic]:
    """Topics of a summary, in order. Empty when the section is absent."""
    lines = topics_section(summary)
    if not lines:
        return []
    kind = _heading_kind(lines)
    if kind is None:
        return []

    topics: list[Topic] = []
    title: str | None = None
    body: list[str] = []

    def close() -> None:
        if title:
            topics.append(Topic(title=title, body="\n".join(body).strip("\n")))

    for line in lines:
        heading = kind.match(line) if _is_flush_left(line) else None
        if heading:
            new_title, inline = _split_heading(heading["rest"])
            if new_title.replace(" ", "") in _FIELD_LABELS:
                body.append(line)
                continue
            close()
            title, body = new_title, [inline] if inline else []
        elif title is not None:
            body.append(line)
    close()
    return topics
