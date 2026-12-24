"""LevelManager: manages canonical Sudoku levels (data/levels) and isolated progress (data/progress)."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .board_config import BoardConfig, BoardConfigError
from .difficulty_analyzer import DifficultyAnalyzer
from .score_manager import ScoringConfig
from .sudoku_board import BoardValidationError, SudokuBoard
from .sudoku_validator import SudokuValidator

_ID_PATTERN = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")
_VALID_DIFFICULTIES = ("easy", "medium", "hard", "expert", "custom")


class LevelValidationError(ValueError):
    """Raised when a Sudoku level or progress payload violates schema rules."""


class LevelNotFoundError(FileNotFoundError):
    """Raised when a requested level ID does not exist."""


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def compute_puzzle_signature(puzzle: list[list[str | None]]) -> str:
    serialized = json.dumps(puzzle, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def _default_sample_levels() -> list[dict[str, Any]]:
    sample_4x4 = [
        ["1", None, None, "4"],
        [None, "4", "1", None],
        [None, "1", "4", None],
        ["4", "3", None, "1"],
    ]
    sample_9x9 = [
        ["5", "3", None, None, "7", None, None, None, None],
        ["6", None, None, "1", "9", "5", None, None, None],
        [None, "9", "8", None, None, None, None, "6", None],
        ["8", None, None, None, "6", None, None, None, "3"],
        ["4", None, None, "8", None, "3", None, None, "1"],
        ["7", None, None, None, "2", None, None, None, "6"],
        [None, "6", None, None, None, None, "2", "8", None],
        [None, None, None, "4", "1", "9", None, None, "5"],
        [None, None, None, None, "8", None, None, "7", "9"],
    ]
    sample_16x16_full = [
        [
            "123456789ABCDEFG"[(4 * (r % 4) + (r // 4) + c) % 16]
            for c in range(16)
        ]
        for r in range(16)
    ]
    sample_16x16: list[list[str | None]] = [list(row) for row in sample_16x16_full]
    # Remove 64 deterministic clues on 16×16 keeping fast clean uniqueness
    for r in range(16):
        for offset in (0, 5, 10, 15):
            sample_16x16[r][(r + offset) % 16] = None

    return [
        {
            "id": "starter-4x4",
            "name": "Starter 4×4",
            "description": "Bảng 4×4 (khối 2×2, ký hiệu 1–4) khởi động nhanh.",
            "size": 4,
            "boxRows": 2,
            "boxColumns": 2,
            "symbols": ["1", "2", "3", "4"],
            "puzzle": sample_4x4,
            "isFavorite": False,
            "published": True,
        },
        {
            "id": "classic-9x9",
            "name": "Classic 9×9",
            "description": "Sudoku cổ điển 9×9 (khối 3×3, ký hiệu 1–9) có nghiệm duy nhất.",
            "size": 9,
            "boxRows": 3,
            "boxColumns": 3,
            "symbols": ["1", "2", "3", "4", "5", "6", "7", "8", "9"],
            "puzzle": sample_9x9,
            "isFavorite": True,
            "published": True,
        },
        {
            "id": "challenge-16x16",
            "name": "Mega 16×16",
            "description": "Sudoku mở rộng 16×16 (khối 4×4, ký hiệu 1–9 và A–G).",
            "size": 16,
            "boxRows": 4,
            "boxColumns": 4,
            "symbols": list("123456789ABCDEFG"),
            "puzzle": sample_16x16,
            "isFavorite": False,
            "published": True,
        },
    ]


class LevelManager:
    """Manages canonical Sudoku levels and separate per-level progress JSON persistence."""

    def __init__(self, storage_dir: Path | str | None = None, seed_defaults: bool = True) -> None:
        base_dir = Path(storage_dir) if storage_dir is not None else (Path(__file__).resolve().parents[2] / "data")
        # If caller passes a dir specifically for levels (like tmp_path), support levels + sibling progress cleanly
        if storage_dir is not None:
            self.levels_dir = base_dir / "levels"
            self.progress_dir = base_dir / "progress"
            self.history_path = base_dir / "history.json"
        else:
            self.levels_dir = base_dir / "levels"
            self.progress_dir = base_dir / "progress"
            self.history_path = base_dir / "history.json"
        self.levels_dir.mkdir(parents=True, exist_ok=True)
        self.progress_dir.mkdir(parents=True, exist_ok=True)
        if seed_defaults:
            self.ensure_default_levels()

    def _level_path(self, level_id: str) -> Path:
        if not isinstance(level_id, str) or not _ID_PATTERN.match(level_id):
            raise LevelValidationError(
                "Level ID must be 1-64 characters using only letters, digits, '-' or '_'."
            )
        return self.levels_dir / f"{level_id}.json"

    def _progress_path(self, level_id: str) -> Path:
        if not isinstance(level_id, str) or not _ID_PATTERN.match(level_id):
            raise LevelValidationError("Invalid level ID for progress.")
        return self.progress_dir / f"{level_id}.json"

    def ensure_default_levels(self) -> None:
        if list(self.levels_dir.glob("*.json")):
            return
        for sample in _default_sample_levels():
            self.create_level(sample)

    @staticmethod
    def validate_level_payload(payload: dict[str, Any], *, compat: bool = True) -> dict[str, Any]:
        if not isinstance(payload, dict):
            raise LevelValidationError("Level payload must be a JSON object.")

        level_id = str(payload.get("id", "")).strip()
        if not _ID_PATTERN.match(level_id):
            raise LevelValidationError(
                "Level ID must be 1-64 characters using only letters, digits, '-' or '_'."
            )
        name = str(payload.get("name", "")).strip()
        if not name:
            raise LevelValidationError("Level name cannot be empty.")

        raw_puzzle = payload.get("puzzle", payload.get("grid"))
        if not isinstance(raw_puzzle, list) or not raw_puzzle:
            raise LevelValidationError("Level payload must include a non-empty 'puzzle' grid.")

        try:
            cfg = BoardConfig.from_dict({
                "size": payload.get("size", len(raw_puzzle)),
                "boxRows": payload.get("boxRows", payload.get("box_rows")),
                "boxColumns": payload.get("boxColumns", payload.get("box_columns")),
                "symbols": payload.get("symbols"),
            })
            puzzle_board = SudokuBoard(config=cfg, grid=raw_puzzle, compat=compat)
        except (BoardConfigError, BoardValidationError) as exc:
            raise LevelValidationError(str(exc)) from exc

        check_puzzle = SudokuValidator.validate_board(puzzle_board)
        if not check_puzzle["valid"]:
            raise LevelValidationError(
                f"Puzzle contains rule conflicts: {check_puzzle['errors'][0]['message']}"
            )
        canonical_puzzle = puzzle_board.to_canonical_grid()

        # Validate solution if explicitly provided; otherwise try solving/analyzing
        raw_solution = payload.get("solution")
        canonical_solution: list[list[str]] | None = None
        if raw_solution is not None:
            try:
                sol_board = SudokuBoard(config=cfg, grid=raw_solution, compat=compat)
            except BoardValidationError as exc:
                raise LevelValidationError(f"Invalid solution grid: {exc}") from exc
            check_sol = SudokuValidator.validate_board(sol_board)
            if not check_sol["completed"]:
                raise LevelValidationError("Provided solution is incomplete or violates Sudoku rules.")
            # Verify solution matches every given in puzzle
            for r in range(cfg.size):
                for c in range(cfg.size):
                    if canonical_puzzle[r][c] is not None and sol_board.cells[r][c].value != canonical_puzzle[r][c]:
                        raise LevelValidationError(
                            f"Solution mismatch with puzzle given at ({r + 1}, {c + 1})."
                        )
            canonical_solution = [[cell.value or "" for cell in row] for row in sol_board.cells]

        analysis = DifficultyAnalyzer.analyze(
            config=cfg,
            grid=canonical_puzzle,
            max_states=25_000,
            timeout_seconds=3.0,
        )
        has_unique = bool(analysis["hasUniqueSolution"])
        if canonical_solution is None and has_unique and analysis["solutions"]:
            canonical_solution = analysis["solutions"][0]
        elif canonical_solution is None and payload.get("solution") is None and analysis["solutions"]:
            if has_unique:
                canonical_solution = analysis["solutions"][0]

        published = bool(payload.get("published", True))
        raw_diff = payload.get("difficulty")
        if raw_diff is not None and str(raw_diff).strip().lower() in _VALID_DIFFICULTIES:
            difficulty = str(raw_diff).strip().lower()
        else:
            difficulty = analysis["difficulty"]

        required_techniques = payload.get("requiredTechniques")
        if not isinstance(required_techniques, list):
            required_techniques = analysis["requiredTechniques"]

        score_reward = ScoringConfig.from_dict(
            payload.get("scoreReward", payload.get("scoring"))
        ).to_dict()

        now = _utc_now_iso()
        return {
            "id": level_id,
            "name": name,
            "description": str(payload.get("description", "")).strip(),
            "size": cfg.size,
            "boxRows": cfg.box_rows,
            "boxColumns": cfg.box_columns,
            "symbols": list(cfg.symbols),
            "puzzle": canonical_puzzle,
            "solution": canonical_solution,
            "difficulty": difficulty,
            "emptyCellCount": check_puzzle["empty_count"],
            "requiredTechniques": list(required_techniques),
            "scoreReward": score_reward,
            "hasUniqueSolution": has_unique if "hasUniqueSolution" not in payload else bool(payload["hasUniqueSolution"] and has_unique),
            "isFavorite": bool(payload.get("isFavorite", payload.get("is_favorite", False))),
            "published": published,
            "createdAt": payload.get("createdAt") or payload.get("created_at") or now,
            "updatedAt": now,
        }

    def _read_json(self, path: Path) -> dict[str, Any]:
        with path.open("r", encoding="utf-8") as fh:
            return json.load(fh)

    def _write_json(self, path: Path, data: dict[str, Any]) -> None:
        with path.open("w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)

    def list_levels(
        self,
        *,
        query: str | None = None,
        size: int | None = None,
        difficulty: str | None = None,
        favorite_only: bool = False,
    ) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        q = query.strip().lower() if query else ""
        for path in sorted(self.levels_dir.glob("*.json")):
            try:
                lvl = self._read_json(path)
            except (OSError, json.JSONDecodeError):
                continue
            if size is not None and lvl.get("size") != size:
                continue
            if difficulty and difficulty != "all" and lvl.get("difficulty") != difficulty:
                continue
            if favorite_only and not lvl.get("isFavorite", False):
                continue
            if q and q not in lvl.get("name", "").lower() and q not in lvl.get("id", "").lower():
                continue
            results.append(lvl)
        results.sort(key=lambda item: (item.get("size", 9), item.get("id", "")))
        return results

    def get_level(self, level_id: str) -> dict[str, Any]:
        path = self._level_path(level_id)
        if not path.exists():
            raise LevelNotFoundError(f"Level '{level_id}' does not exist.")
        return self._read_json(path)

    def create_level(self, payload: dict[str, Any]) -> dict[str, Any]:
        normalized = self.validate_level_payload(payload)
        path = self._level_path(normalized["id"])
        if path.exists():
            raise LevelValidationError(f"Level ID '{normalized['id']}' already exists.")
        now = _utc_now_iso()
        normalized["createdAt"] = now
        normalized["updatedAt"] = now
        self._write_json(path, normalized)
        return normalized

    def update_level(self, level_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        old_path = self._level_path(level_id)
        if not old_path.exists():
            raise LevelNotFoundError(f"Level '{level_id}' does not exist.")
        existing = self._read_json(old_path)
        merged = dict(payload)
        merged.setdefault("id", level_id)
        merged["createdAt"] = existing.get("createdAt") or _utc_now_iso()
        normalized = self.validate_level_payload(merged)
        new_path = self._level_path(normalized["id"])
        if new_path != old_path and new_path.exists():
            raise LevelValidationError(f"Target level ID '{normalized['id']}' already exists.")
        self._write_json(new_path, normalized)
        if new_path != old_path and old_path.exists():
            old_path.unlink()
        return normalized

    def copy_level(self, level_id: str, new_id: str | None = None, new_name: str | None = None) -> dict[str, Any]:
        src = self.get_level(level_id)
        candidate_id = new_id or f"{level_id}-copy"
        idx = 2
        while (self.levels_dir / f"{candidate_id}.json").exists():
            candidate_id = f"{level_id}-copy-{idx}"
            idx += 1
        copied = dict(src)
        copied["id"] = candidate_id
        copied["name"] = new_name or f"{src['name']} (Bản sao)"
        copied.pop("createdAt", None)
        copied.pop("updatedAt", None)
        return self.create_level(copied)

    def delete_level(self, level_id: str) -> None:
        path = self._level_path(level_id)
        if not path.exists():
            raise LevelNotFoundError(f"Level '{level_id}' does not exist.")
        path.unlink()
        prog_path = self._progress_path(level_id)
        if prog_path.exists():
            prog_path.unlink()

    def export_level_json(self, level_id: str) -> str:
        return json.dumps(self.get_level(level_id), ensure_ascii=False, indent=2)

    def export_batch_json(self) -> str:
        return json.dumps(self.list_levels(), ensure_ascii=False, indent=2)

    def import_json(self, raw_json: str, *, overwrite: bool = False) -> list[dict[str, Any]]:
        try:
            parsed = json.loads(raw_json)
        except json.JSONDecodeError as exc:
            raise LevelValidationError(f"Invalid JSON input: {exc}") from exc

        items = parsed if isinstance(parsed, list) else [parsed]
        imported: list[dict[str, Any]] = []
        for idx, item in enumerate(items):
            if not isinstance(item, dict):
                raise LevelValidationError(f"Item #{idx + 1} must be a JSON object.")
            # Allow importing raw StandardSudokuJSON ({size, grid}) by supplying default id/name
            candidate = dict(item)
            if "id" not in candidate:
                candidate["id"] = f"imported-{int(datetime.now(timezone.utc).timestamp())}-{idx + 1}"
            if "name" not in candidate:
                candidate["name"] = candidate["id"]
            path = self._level_path(str(candidate["id"]))
            if path.exists():
                if not overwrite:
                    raise LevelValidationError(f"Level '{candidate['id']}' already exists (enable overwrite).")
                imported.append(self.update_level(candidate["id"], candidate))
            else:
                imported.append(self.create_level(candidate))
        return imported

    # --- Isolated Player Progress Persistence (Phase 8 contract) ---
    def save_progress(self, level_id: str, progress_data: dict[str, Any]) -> dict[str, Any]:
        lvl = self.get_level(level_id)
        cfg = BoardConfig.from_dict(lvl)
        raw_grid = progress_data.get("playerGrid")
        if not isinstance(raw_grid, list) or len(raw_grid) != cfg.size:
            raise LevelValidationError("playerGrid size mismatch with level.")
        norm_board = SudokuBoard(config=cfg, grid=raw_grid, compat=True)

        notes = progress_data.get("notes")
        if notes is None:
            notes = [[[] for _ in range(cfg.size)] for _ in range(cfg.size)]

        record = {
            "levelId": level_id,
            "size": cfg.size,
            "puzzleSignature": compute_puzzle_signature(lvl["puzzle"]),
            "levelUpdatedAt": lvl["updatedAt"],
            "playerGrid": norm_board.to_canonical_grid(),
            "notes": notes,
            "elapsedSeconds": max(0, int(progress_data.get("elapsedSeconds", 0))),
            "hintsUsed": max(0, int(progress_data.get("hintsUsed", 0))),
            "errors": max(0, int(progress_data.get("errors", 0))),
            "completed": bool(progress_data.get("completed", False)),
            "score": max(0, int(progress_data.get("score", 0))),
            "compatible": True,
            "updatedAt": _utc_now_iso(),
        }
        self._write_json(self._progress_path(level_id), record)
        return record

    def load_progress(self, level_id: str) -> dict[str, Any] | None:
        lvl = self.get_level(level_id)
        path = self._progress_path(level_id)
        if not path.exists():
            return None
        record = self._read_json(path)
        expected_sig = compute_puzzle_signature(lvl["puzzle"])
        compatible = (
            record.get("size") == lvl["size"]
            and record.get("puzzleSignature") == expected_sig
        )
        record["compatible"] = compatible
        return record

    def delete_progress(self, level_id: str) -> bool:
        path = self._progress_path(level_id)
        if path.exists():
            path.unlink()
            return True
        return False

    def record_history(self, entry: dict[str, Any]) -> dict[str, Any]:
        history = self.list_history()
        record = {
            "levelId": str(entry.get("levelId", "")),
            "levelName": str(entry.get("levelName", "")),
            "size": int(entry.get("size", 9)),
            "difficulty": str(entry.get("difficulty", "custom")),
            "elapsedSeconds": max(0, int(entry.get("elapsedSeconds", 0))),
            "hintsUsed": max(0, int(entry.get("hintsUsed", 0))),
            "errors": max(0, int(entry.get("errors", 0))),
            "score": max(0, int(entry.get("score", 0))),
            "completedAt": _utc_now_iso(),
        }
        history.insert(0, record)
        history = history[:100]
        with self.history_path.open("w", encoding="utf-8") as fh:
            json.dump(history, fh, ensure_ascii=False, indent=2)
        return record

    def list_history(self) -> list[dict[str, Any]]:
        if not self.history_path.exists():
            return []
        try:
            with self.history_path.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
            return data if isinstance(data, list) else []
        except (OSError, json.JSONDecodeError):
            return []
