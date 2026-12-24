"""Shared atomic JSON persistence utilities for Phase 8 Progress, History, Statistics, and Custom Levels."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Sequence


CURRENT_SCHEMA_VERSION = 1


def compute_puzzle_signature(
    *,
    width: int,
    height: int,
    mine_count: int,
    mine_positions: Sequence[Sequence[int]] | None = None,
    start_cell: Sequence[int] | None = None,
) -> str:
    """Deterministic compatibility signature for saved fixed/custom levels and active progress."""
    payload = {
        "width": int(width),
        "height": int(height),
        "mineCount": int(mine_count),
        "minePositions": sorted([int(p[0]), int(p[1])] for p in mine_positions) if mine_positions is not None else None,
        "startCell": [int(start_cell[0]), int(start_cell[1])] if start_cell is not None else None,
    }
    raw = json.dumps(payload, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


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
        last_err: OSError | None = None
        for attempt in range(8):
            try:
                os.replace(tmp_path, path)
                last_err = None
                break
            except PermissionError as exc:
                last_err = exc
                time.sleep(0.01 * (attempt + 1))
        if last_err is not None:
            raise last_err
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
