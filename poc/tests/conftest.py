import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from refund_assistant import config  # noqa: E402


@pytest.fixture(autouse=True)
def isolated_state(tmp_path, monkeypatch):
    """Each test gets its own copy of the data and its own .state folder."""
    data = tmp_path / "data"
    shutil.copytree(config.ROOT / "data", data)
    monkeypatch.setattr(config, "DATA", data)
    monkeypatch.setattr(config, "STATE", tmp_path / ".state")
    monkeypatch.setenv("LLM_MODE", "offline")
    config.clear_overrides()
    yield
    config.clear_overrides()
