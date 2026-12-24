"""Shared atomic JSON persistence utilities for Phase 8 Progress, History, Statistics, and Custom Levels."""

from __future__ import annotations

import json
import os
import tempfile
import threading
from pathlib import Path
from typing import Any


def get_data_root(data_dir: str | Path | None = None) -> Path:
    """Resolve storage root cleanly, respecting `MINESWEEPER_DATA_DIR`."""
    env_dir = os.environ.get("MINESWEEPER_DATA_DIR")
    return Path(data_dir or env_dir or (Path(__file__).resolve().parents[2] / "data"))


_FILE_LOCKS_GUARD = threading.Lock()
_FILE_LOCKS: dict[Path, threading.Lock] = {}


def get_file_lock(path: Path) -> threading.Lock:
    resolved = path.resolve()
    with _FILE_LOCKS_GUARD:
        lock = _FILE_LOCKS.get(resolved)
        if lock is None:
            lock = threading.Lock()
            _FILE_LOCKS[resolved] = lock
        return lock


def atomic_write_json(path: Path, payload: Any) -> None:
    """Write JSON atomically via temp file + `os.replace` to prevent partial/corrupt writes."""
    path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(payload, ensure_ascii=False, indent=2)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{path.stem}.",
        suffix=".tmp",
        dir=str(path.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(serialized)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, path)
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def safe_read_json(path: Path, default_factory: Any) -> tuple[Any, bool]:
    """Read JSON safely, returning `(data, recovered_from_corruption)`."""
    if not path.exists():
        return default_factory(), False
    try:
        raw = path.read_text(encoding="utf-8")
        if not raw.strip():
            return default_factory(), True
        data = json.loads(raw)
        expected = default_factory()
        if type(data) is not type(expected):
            return expected, True
        return data, False
    except (OSError, json.JSONDecodeError, ValueError):
        return default_factory(), True
