"""Ensure MinesweeperStudio root is on sys.path and isolate data directory for pytest."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture(autouse=True)
def _isolated_data_dir(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    if "MINESWEEPER_DATA_DIR" not in os.environ:
        monkeypatch.setenv("MINESWEEPER_DATA_DIR", str(tmp_path / "minesweeper_data"))
