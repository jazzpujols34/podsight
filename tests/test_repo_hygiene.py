"""Patterns this codebase removed and must not grow back.

An agent copies what it sees. One suppression or one `if podcast == "gooaye"`
in the tree becomes ten, so the count is held at zero here rather than in prose.
"""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SOURCES = [*ROOT.glob("src/**/*.py"), *ROOT.glob("tests/**/*.py")]
THIS_FILE = Path(__file__).resolve()

SHOW = r"""["'](?:gooaye|yutinghao|zhaohua)["']"""
BANNED = {
    "lint suppression": re.compile(r"#\s*noqa"),
    "type suppression": re.compile(r"#\s*type:\s*ignore"),
    "import path hack": re.compile(r"sys\.path\.(?:insert|append)"),
    "optional import of a dependency": re.compile(r"except\s+\(?\s*(?:ImportError|ModuleNotFoundError)"),
    "branch on a show's name": re.compile(rf"(?:==|!=|\bin)\s*\(?\s*{SHOW}|{SHOW}\s*(?:==|!=)"),
}
# Optional extras (pillow, tweepy, provider SDKs) are probed in exactly these places.
OPTIONAL_IMPORT_SITES = {
    "src/podsight/social/image_generator.py",
    "src/podsight/social/publishers/twitter.py",
}


@pytest.mark.parametrize("name", BANNED)
def test_banned_pattern_is_absent(name):
    pattern = BANNED[name]
    hits = []
    for path in SOURCES:
        relative = path.relative_to(ROOT).as_posix()
        if path == THIS_FILE or (name.startswith("optional import") and relative in OPTIONAL_IMPORT_SITES):
            continue
        if name.startswith("branch on") and relative.startswith("tests/"):
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if pattern.search(line):
                hits.append(f"{relative}:{number}: {line.strip()}")
    assert hits == []


def test_agent_instructions_stay_small():
    """CLAUDE.md is loaded into every agent session; rules belong in checks, not here."""
    assert len((ROOT / "CLAUDE.md").read_bytes()) < 4096
