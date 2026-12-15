"""Shared fixtures: a small real-data corpus copied to a scratch directory."""
import shutil
from pathlib import Path

import pytest

from podsight import config

FIXTURE_DATA = Path(__file__).parent / "fixtures" / "data"


@pytest.fixture
def corpus(tmp_path, monkeypatch):
    """Scratch copy of tests/fixtures/data, wired in as the data directory."""
    data = tmp_path / "data"
    shutil.copytree(FIXTURE_DATA, data)
    monkeypatch.setattr(config, "DATA_DIR", data)
    return data


@pytest.fixture
def gooaye(corpus):
    return config.get_podcast_config("gooaye")


@pytest.fixture
def yutinghao(corpus):
    return config.get_podcast_config("yutinghao")


@pytest.fixture
def zhaohua(corpus):
    return config.get_podcast_config("zhaohua")
