"""Telegram formatter - comprehensive format with full content."""

import re
from typing import Any

from .base import BaseFormatter, SummaryContent


class TelegramFormatter(BaseFormatter):
    """Format content for Telegram Bot API."""

    platform = "telegram"
    CHAR_LIMIT = 4096  # Telegram message limit

    def format(self, content: SummaryContent) -> dict[str, Any]:
        """Create Telegram message from summary content."""
        message = self._create_message(content)

        return {
            "message": message,
            "char_count": len(message),
        }

    def _create_message(self, content: SummaryContent) -> str:
        """Create Telegram message with HTML formatting - comprehensive version."""
        lines = []

        # Header
        lines.append(f"<b>{content.podcast_name}</b>")
        lines.append(f"{content.episode_id}")
        lines.append("")

        # One-liner
        if content.one_liner:
            one_liner = self.strip_markdown(content.one_liner).strip('"「」')
            lines.append(f"<i>{one_liner}</i>")
            lines.append("")

        # Topics - extract main topics only (not sub-bullets)
        main_topics = content.topics
        if main_topics:
            lines.append("<b>主要討論話題：</b>")
            for topic in main_topics[:6]:  # Up to 6 main topics
                clean_topic = self.strip_markdown(topic)
                if len(clean_topic) > 150:
                    clean_topic = clean_topic[:147] + "..."
                lines.append(f"• {clean_topic}")
            lines.append("")

        # Tickers
        tickers = content.get_all_tickers()
        if tickers:
            ticker_list = ", ".join(tickers[:10])  # Limit to 10
            lines.append(f"<b>提到的標的：</b> {ticker_list}")
            lines.append("")

        # Quotes
        if content.quotes:
            lines.append(f"<b>{content.host} 金句：</b>")
            for quote in content.quotes[:3]:
                clean_quote = self.strip_markdown(quote).strip('"「」')
                if len(clean_quote) > 150:
                    clean_quote = clean_quote[:147] + "..."
                lines.append(f"「{clean_quote}」")
            lines.append("")

        # 冷笑話 section (for yutinghao)
        jokes = self._extract_jokes(content.raw_text)
        if jokes:
            lines.append("<b>冷笑話精選：</b>")
            for joke in jokes[:2]:  # Up to 2 jokes
                clean_joke = self.strip_markdown(joke)
                if len(clean_joke) > 200:
                    clean_joke = clean_joke[:197] + "..."
                lines.append(f"• {clean_joke}")
            lines.append("")

        # Add frontend link
        url = content.get_frontend_url() if content.podcast_slug else None
        if url:
            lines.append(f'🔗 <a href="{url}">閱讀完整摘要</a>')
            lines.append("")

        message = "\n".join(lines)

        # Enforce limit - truncate if needed
        if len(message) > self.CHAR_LIMIT:
            message = message[:self.CHAR_LIMIT - 50] + "\n\n<i>...內容過長，已截斷</i>"

        return message

    def _extract_jokes(self, text: str) -> list[str]:
        """Extract jokes from 冷笑話 section."""
        jokes: list[str] = []

        # Find 冷笑話 section
        match = re.search(r'冷笑話.*?\n(.*?)(?=\n###|\n---|\Z)', text, re.DOTALL | re.IGNORECASE)
        if not match:
            return jokes

        section = match.group(1)

        # Parse jokes - each starts with a top-level item (bullet or numbered)
        # containing a bold title like **【賓利車與淹水】**
        current_title = ""
        current_parts: dict[str, str] = {}  # key: 情節/笑點/寓意, value: text

        def _flush_joke():
            if not current_title:
                return
            # Build joke text: title + story + punchline
            parts = []
            parts.append(f"【{current_title}】")
            story = current_parts.get("情節", "")
            punchline = current_parts.get("笑點", "")
            # For short jokes without sub-structure, use any available text
            if not story and not punchline:
                # Grab first non-empty part
                for v in current_parts.values():
                    if v:
                        parts.append(v)
                        break
            else:
                if story:
                    parts.append(story)
                if punchline:
                    parts.append(punchline)
            if len(parts) > 1:
                jokes.append(" ".join(parts))

        for line in section.split('\n'):
            stripped = line.strip()
            if not stripped:
                continue

            # Top-level joke header: bullet or numbered, with bold title
            is_top = (
                re.match(r'^[-*]\s+\*\*', stripped) or
                re.match(r'^\d+\.\s+\*\*', stripped)
            ) and not line.startswith('    ')

            if is_top:
                _flush_joke()
                # Extract title from bold markers like **【賓利車與淹水】**
                title_match = re.search(r'\*\*[【\[]?(.+?)[】\]]?\*\*', stripped)
                current_title = title_match.group(1).rstrip("：:") if title_match else ""
                current_parts = {}
                continue

            # Sub-bullet with label: *   **情節：** content
            sub_match = re.match(r'^[-*]\s+\*\*(.+?)[：:]\*\*\s*(.*)', stripped)
            if sub_match and current_title:
                label = sub_match.group(1).strip()
                content = sub_match.group(2).strip()
                # Strip inner bold markers from content
                content = re.sub(r'\*\*(.+?)\*\*', r'\1', content)
                current_parts[label] = content
                continue

            # Unlabeled sub-bullet content
            if current_title and stripped.startswith(('*', '-')):
                content = re.sub(r'^[-*]\s+', '', stripped)
                content = re.sub(r'\*\*(.+?)\*\*', r'\1', content)
                if content:
                    current_parts.setdefault("_other", "")
                    current_parts["_other"] += " " + content

        _flush_joke()
        return jokes
