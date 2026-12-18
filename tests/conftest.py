"""Every test gets its own database and log folder, so tests never touch real data or each other."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


@pytest.fixture(autouse=True)
def isolated_state(monkeypatch, tmp_path_factory):
    folder = tmp_path_factory.mktemp("state")
    monkeypatch.setenv("SHOPBUDDY_DB", str(folder / "test.sqlite3"))
    monkeypatch.setenv("SHOPBUDDY_LOG_DIR", str(folder / "logs"))
    return folder
