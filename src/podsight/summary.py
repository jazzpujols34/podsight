"""Parse a summary file (LLM-written markdown) into structured sections."""
from __future__ import annotations

import re
from typing import Any

from podsight.topics import split_topics


def normalize_stock_symbol(symbol: str) -> str:
    """Normalize stock symbol for consistent indexing."""
    # Remove parentheses content for matching
    clean = re.sub(r"\s*\([^)]+\)", "", symbol).strip()
    return clean.lower()


def strip_markdown(text: str) -> str:
    """Remove markdown formatting from text."""
    if not text:
        return ""
    # Remove bold markers
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    # Remove italic markers
    text = re.sub(r"\*(.+?)\*", r"\1", text)
    # Remove bullet points at start of lines
    text = re.sub(r"^\s*[\*\-•]\s*", "", text, flags=re.MULTILINE)
    # Remove nested bullet points
    text = re.sub(r"\n\s*[\*\-•]\s*", " ", text)
    # Remove markdown links [text](url)
    text = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", text)
    # Remove inline code
    text = re.sub(r"`([^`]+)`", r"\1", text)
    # Remove extra whitespace
    text = re.sub(r"\s+", " ", text)
    # Remove leading/trailing whitespace
    text = text.strip()
    return text


# Trailing per-topic fields the page shows elsewhere (stock chips) or not at all.
_TOPIC_TAIL_FIELDS = (
    # The colon is what makes it a field: prose such as 「SRAM 相關標的的飆漲」 is kept.
    re.compile(r"\s*(?:[-*•]\s*)?\**相關標的\**\s*[：:].*", re.DOTALL),
    re.compile(r"\s*\*\s*\*\*利[多空]因素.*", re.DOTALL),
    re.compile(r"\s*\*\s*\*\*市場背景.*", re.DOTALL),
)


def _topic_text(body: str) -> str:
    """A topic body as plain prose, without its trailing fields."""
    for field in _TOPIC_TAIL_FIELDS:
        body = field.sub("", body)
    return strip_markdown(body)


def parse_summary(content: str) -> dict[str, Any]:
    """Parse markdown summary into structured sections."""
    sections: dict[str, Any] = {
        "tldr": "",
        "topics": [],
        "strategies": [],
        "stocks": [],
        "quotes": [],
        "risks": [],
        "humor": [],
        "qa": [],
        "conclusion": "",
    }

    # Extract TLDR (一句話總結) - handle ### **Title** or ### Title formats
    tldr_match = re.search(r"###\s*\*?\*?一句話總結\*?\*?\s*\n+(.+?)(?=\n---|\n###(?!#)|$)", content, re.DOTALL)
    if tldr_match:
        sections["tldr"] = strip_markdown(tldr_match.group(1))

    # Fallback: **一句話總結** without ### prefix
    if not sections["tldr"]:
        tldr_match2 = re.search(r"\*\*一句話總結\*\*\s*\n+(.+?)(?=\n---|\n###|\n\*\*|$)", content, re.DOTALL)
        if tldr_match2:
            sections["tldr"] = strip_markdown(tldr_match2.group(1))

    # Fallback: first non-empty line if no header found and content starts with text (not ### or **)
    if not sections["tldr"]:
        first_line = content.strip().split("\n")[0].strip()
        if first_line and not first_line.startswith("#") and not first_line.startswith("**") and not first_line.startswith("這集") and not first_line.startswith("這是"):
            sections["tldr"] = strip_markdown(first_line)

    for topic in split_topics(content):
        sections["topics"].append({"title": topic.title, "content": _topic_text(topic.body)})

    # Extract strategies (操作心法) - handle multiple section names
    strategies_match = re.search(
        r"###\s*\*?\*?(?:MK\s*的\s*)?操作心法[與和]?作法?\*?\*?\s*\n+(.+?)(?=\n---|\n###(?!#)|$)",
        content,
        re.DOTALL,
    )
    if not strategies_match:
        strategies_match = re.search(
            r"###\s*\*?\*?(?:兆華的)?操作建議\*?\*?\s*\n+(.+?)(?=\n---|\n###(?!#)|$)", content, re.DOTALL
        )
    if not strategies_match:
        # Try zhaohua format: 本集來賓與高手觀點
        strategies_match = re.search(
            r"###\s*\*?\*?本集來賓與高手觀點\*?\*?\s*\n+(.+?)(?=\n---|\n###(?!#)|$)", content, re.DOTALL
        )
    if not strategies_match:
        # Try yutinghao format: 財經觀點與分析
        strategies_match = re.search(
            r"###\s*\*?\*?財經觀點與分析\*?\*?\s*\n+(.+?)(?=\n---|\n###(?!#)|$)", content, re.DOTALL
        )
    if strategies_match:
        strategies_text = strategies_match.group(1)
        # Strip 來賓資訊 bio block — only keep content after 操作心法 header
        mindset_split = re.split(r"\*\*高手的操作心法[與和]?作法\*\*[：:\s]*", strategies_text)
        if len(mindset_split) > 1:
            strategies_text = mindset_split[-1]
        strategy_items = []

        # Format 1: Numbered list with nested bullets
        # 1.  **Title**\n    Content\n    *   **Sub:** details
        numbered_items = re.findall(
            r"(\d+)\.\s+\*\*([^*\n]+)\*\*\s*\n((?:[ \t]+.*?\n?)*?)(?=\n\d+\.|\n---|\n###|$)",
            strategies_text,
            re.MULTILINE,
        )
        if numbered_items:
            for _num, title, content_text in numbered_items:
                # Parse nested sub-bullets within content
                sub_items = re.findall(r"\*\s+\*\*([^*]+)\*\*[：:]\s*(.+?)(?=\n\s*\*\s+\*\*|\n\d+\.|\n---|$)", content_text, re.DOTALL)
                if sub_items:
                    # Build full content with sub-items
                    full_content = []
                    for sub_title, sub_content in sub_items:
                        full_content.append(f"{strip_markdown(sub_title)}：{strip_markdown(sub_content)}")
                    strategy_items.append((title, "\n".join(full_content)))
                else:
                    # No sub-items, just use content directly
                    strategy_items.append((title, content_text))

        # Format 2: Numbered list with same-line content (no nested bullets)
        # 1. **Title:** Content on same line
        if not strategy_items:
            numbered_sameline = re.findall(
                r"\d+\.\s+\*\*([^*]+)\*\*\s*(.+?)(?=\n\d+\.|\n---|\n###|$)",
                strategies_text,
                re.DOTALL,
            )
            if numbered_sameline:
                strategy_items = numbered_sameline

        # Format 3: Bullet points with **title:** content or **title** — content
        if not strategy_items:
            strategy_items = re.findall(
                r"\*\s*\*\*([^*]+)\*\*[：:\s]*[—\-]?\s*(.+?)(?=\n\*\s*\*\*|\n---|\n###|$)",
                strategies_text,
                re.DOTALL,
            )

        if strategy_items:
            for title, content_text in strategy_items:
                clean_title = strip_markdown(title).rstrip("：: ")
                clean_content = strip_markdown(content_text).lstrip("：: ")
                full_text = f"{clean_title}：{clean_content}"
                if full_text and len(full_text) > 10:
                    sections["strategies"].append(full_text)
        else:
            # Fallback: simple bullet points
            bullets = re.findall(r"[•\-\*]\s*(.+?)(?=\n[•\-\*]|\n\n|$)", strategies_text, re.DOTALL)
            sections["strategies"] = [strip_markdown(b) for b in bullets if b.strip() and len(b.strip()) > 10]

    # Extract stocks (提到的股票) - handle ### **Title** or ### Title formats
    stocks_match = re.search(
        r"###\s*\*?\*?提到的股票.*?\*?\*?\s*\n+(.+?)(?=\n---|\n###(?!#)|$)", content, re.DOTALL
    )
    if stocks_match:
        stocks_text = stocks_match.group(1)
        # Parse stock entries: **symbol** - name or * **symbol**: name (支援 - 和 ：)
        stock_items = re.findall(
            r"\*?\s*\*\*([^*]+)\*\*\s*[\-–：:]\s*(.+?)(?=\n|$)", stocks_text
        )
        if stock_items:
            for symbol, name in stock_items:
                # Clean up - remove trailing punctuation and extra info
                name_clean = re.sub(r"[。，,].*", "", name).strip()
                name_clean = strip_markdown(name_clean)
                symbol_clean = strip_markdown(symbol)
                if symbol_clean:
                    sections["stocks"].append({"symbol": symbol_clean, "name": name_clean})

    # Extract quotes (金句) - handle ### **Title** or ### Title formats and 觀點金句
    quotes_match = re.search(
        r"###\s*\*?\*?(?:謝孟恭|兆華)?.*?(?:的\s*)?(?:觀點[或與]?)?金句.*?\*?\*?\s*\n+(.+?)(?=\n---|\n###(?!#)|$)",
        content,
        re.DOTALL,
    )
    if quotes_match:
        quotes_text = quotes_match.group(1)
        # Parse quotes - look for 「quote」 or **title:** "quote" patterns
        # First try 「」quotes
        quote_items = re.findall(r"[「]([^」]+)[」]", quotes_text)
        if quote_items:
            sections["quotes"] = [strip_markdown(q) for q in quote_items if len(q.strip()) > 10]
        else:
            # Try bullet format with quotes
            bullets = re.findall(r"\*\s*\*\*[^*]+\*\*[：:]\s*[「「]([^」」]+)[」」]", quotes_text)
            if bullets:
                sections["quotes"] = [strip_markdown(q) for q in bullets if len(q.strip()) > 10]
            else:
                # Try simple bullet format
                quote_items = re.findall(r"[•\-\*]\s*(.+?)(?=\n[•\-\*]|\n\n|$)", quotes_text)
                sections["quotes"] = [strip_markdown(q) for q in quote_items if len(q.strip()) > 10]

    # Extract risks (風險提醒) or 市場展望與操作建議 - handle ### **Title** or ### Title formats
    risks_match = re.search(r"###\s*\*?\*?風險提醒\*?\*?\s*\n+(.+?)(?=\n---|\n###(?!#)|$)", content, re.DOTALL)
    if not risks_match:
        # Try zhaohua format: 市場展望與操作建議
        risks_match = re.search(r"###\s*\*?\*?市場展望與操作建議\*?\*?\s*\n+(.+?)(?=\n---|\n###(?!#)|$)", content, re.DOTALL)
    if risks_match:
        risks_text = risks_match.group(1)
        # Parse risks - look for **title:** content or simple bullets
        risk_items = re.findall(r"\*\s*\*\*([^*]+)\*\*[：:\s]*[—\-]?\s*(.+?)(?=\n\*\s*\*\*|\n\n|$)", risks_text, re.DOTALL)
        if risk_items:
            for title, content_text in risk_items:
                clean_title = strip_markdown(title).rstrip("：: ")
                clean_content = strip_markdown(content_text).lstrip("：: ")
                full_text = f"{clean_title}：{clean_content}"
                if full_text:
                    sections["risks"].append(full_text)
        else:
            # Try numbered list format: 1. **Title**：content or 1. content
            numbered_items = re.findall(r"\d+\.\s+\*\*([^*]+)\*\*[：:\s]*[—\-]?\s*(.+?)(?=\n\d+\.|\n\n|$)", risks_text, re.DOTALL)
            if numbered_items:
                for title, content_text in numbered_items:
                    clean_title = strip_markdown(title).rstrip("：: ")
                    clean_content = strip_markdown(content_text).lstrip("：: ")
                    full_text = f"{clean_title}：{clean_content}"
                    if full_text and len(full_text) > 10:
                        sections["risks"].append(full_text)
            else:
                # Try numbered list without bold titles: 1. content
                numbered_plain = re.findall(r"\d+\.\s+(.+?)(?=\n\d+\.|\n\n|$)", risks_text, re.DOTALL)
                if numbered_plain:
                    sections["risks"] = [strip_markdown(r) for r in numbered_plain if r.strip() and len(r.strip()) > 10]
                else:
                    # Simple bullet format
                    bullet_items = re.findall(r"[•\-\*]\s*(.+?)(?=\n[•\-\*]|\n\n|$)", risks_text, re.DOTALL)
                    sections["risks"] = [strip_markdown(r) for r in bullet_items if r.strip() and len(r.strip()) > 10]

    # Extract humor (冷笑話 / 幽默金句)
    humor_match = re.search(
        r"###\s*\*?\*?冷笑話\s*[/／]\s*幽默金句\*?\*?\s*\n+(.+?)(?=\n---|\n###(?!#)|$)", content, re.DOTALL
    )
    if humor_match:
        humor_text = humor_match.group(1)
        # Pre-process: merge orphan lines and sub-bullets with preceding bullet.
        # Handles: multi-line jokes, nested sub-bullets (*   *   ), dash bullets (- **Label:**)
        merged_lines = []
        for line in humor_text.split('\n'):
            stripped = line.strip()
            if not stripped or stripped.startswith('---'):
                continue
            # Top-level bullet: starts with * or - followed by space, or numbered list (1. 2. etc.)
            is_top_bullet = (re.match(r'[*\-]\s', stripped) or re.match(r'\d+\.\s', stripped)) and not line.startswith('    ')
            # Sub-bullet (indented): starts with spaces then * or -
            is_sub_bullet = re.match(r'\s{2,}[*\-]\s', line)
            if is_top_bullet:
                # New top-level bullet item — normalize dash to asterisk
                merged_lines.append(stripped)
            elif is_sub_bullet and merged_lines:
                # Nested sub-bullet — merge into parent (e.g. 歐印 series)
                sub_text = re.sub(r'^[*\-]\s+', '', stripped)
                merged_lines[-1] += ' ' + sub_text
            elif merged_lines:
                # Continuation of previous bullet — append to it
                merged_lines[-1] += ' ' + stripped
            else:
                # Orphan text before any bullet (e.g. standalone jokes)
                merged_lines.append(stripped)

        for raw_bullet in merged_lines:
            # Remove leading bullet marker (*   or -   ) or numbered list (1.  )
            bullet = re.sub(r'^(?:[*\-]\s+|\d+\.\s+)', '', raw_bullet).strip()
            if not bullet:
                continue
            # Skip standalone group headers like "**1. 職場語錄：**" with no content after
            if re.match(r'\*\*\d+\.\s*[^*]+\*\*\s*$', bullet):
                continue
            # Check if it has a bold label: **Label**：content or **Label：** content
            label_match = re.match(r'\*\*([^*]+?)[：:]?\*\*[：:]?\s*(.*)', bullet, re.DOTALL)
            if label_match:
                label = strip_markdown(label_match.group(1).rstrip("：:"))
                content_text = label_match.group(2).strip()
                clean_text = strip_markdown(content_text)
                clean_text = re.sub(r'\s+', ' ', clean_text).strip()
                if clean_text:
                    sections["humor"].append({"label": label, "text": clean_text})
            else:
                # Unlabeled bullet — use full text
                clean_text = strip_markdown(bullet)
                clean_text = re.sub(r'\s+', ' ', clean_text).strip()
                if clean_text and len(clean_text) > 5:
                    sections["humor"].append({"label": "", "text": clean_text})

    # Extract QA (精選留言)
    qa_match = re.search(
        r"###\s*\*?\*?精選留言\*?\*?(?:（如有）)?\s*\n+(.+?)(?=\n---|\n###(?!#)|$)", content, re.DOTALL
    )
    if qa_match:
        qa_text = qa_match.group(1)
        # Parse Q&A pairs: **聽眾問：** ... **MK 答：** ...
        qa_pairs = re.findall(
            r"\*\*聽眾問[：:]\*\*\s*(.+?)\s*\n\s*[-\*]?\s*\*\*MK\s*答[：:]\*\*\s*(.+?)(?=\n\s*[-\*]?\s*\*\*聽眾問|\n---|\n###|$)",
            qa_text,
            re.DOTALL,
        )
        # Investment-related keywords to filter QA
        investment_keywords = re.compile(
            r"股|ETF|基金|標的|買|賣|進場|出場|部位|持股|操作|套牢|停損|加碼|減碼|"
            r"漲|跌|毛利|營收|財報|產業|供應鏈|AI|半導體|記憶體|光通訊|CPO|"
            r"估值|PE|本益比|殖利率|配息|槓桿|融資|水位|趨勢|技術面|基本面|"
            r"市場|盤勢|指數|台積電|美光|NVIDIA|投資|報酬|績效|資金"
        )
        for question, answer in qa_pairs:
            q = strip_markdown(question).strip()
            a = strip_markdown(answer).strip()
            # Only include investment-related QA (combined Q+A must contain investment keywords)
            # Require at least 2 keyword matches to avoid false positives from casual mentions
            if q and a:
                combined = q + " " + a
                matches = investment_keywords.findall(combined)
                if len(matches) >= 2:
                    sections["qa"].append({"question": q, "answer": a})

    # Extract conclusion (本集結論)
    conclusion_match = re.search(
        r"\*\*本集結論[：:]\*\*\s*(.+?)(?=\n\n|$)", content, re.DOTALL
    )
    if conclusion_match:
        sections["conclusion"] = strip_markdown(conclusion_match.group(1))

    return sections


def summary_problems(content: str) -> list[str]:
    """Why a summary cannot be published; empty when it can.

    The summarize step refuses to write a summary with problems and
    `podsight verify` applies the same rule to everything already on disk.
    """
    sections = parse_summary(content)
    problems = []
    if not sections["tldr"]:
        problems.append("no 一句話總結")
    if not sections["topics"]:
        problems.append("no topics under 主要討論話題")
    return problems
