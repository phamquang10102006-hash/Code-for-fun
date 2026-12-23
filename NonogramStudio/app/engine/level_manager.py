"""LevelManager: manages Nonogram levels (CRUD, copy, search, filter, packs, favorites, JSON)."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .board_manager import BoardManager
from .clue_generator import ClueGenerator
from .clue_validator import ClueValidationError, ClueValidator
from .score_manager import ScoringConfig

_ID_PATTERN = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")
_VALID_DIFFICULTIES = ("easy", "medium", "hard", "expert", "custom")


class LevelValidationError(ValueError):
    """Raised when a Nonogram level payload violates schema or clue invariants."""


class LevelNotFoundError(FileNotFoundError):
    """Raised when a requested level ID does not exist."""


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _default_sample_levels() -> list[dict[str, Any]]:
    raw_samples = [
        {
            "id": "heart-5x5",
            "name": "Heart 5x5",
            "description": "Hình trái tim 5x5 cơ bản có nghiệm duy nhất.",
            "answer": [
                [0, 1, 0, 1, 0],
                [1, 1, 1, 1, 1],
                [1, 1, 1, 1, 1],
                [0, 1, 1, 1, 0],
                [0, 0, 1, 0, 0],
            ],
            "difficulty": "easy",
            "pack": "Starter",
            "is_favorite": True,
            "published": True,
        },
        {
            "id": "smile-5x5",
            "name": "Smiley 5x5",
            "description": "Khuôn mặt cười 5x5 dễ suy luận nhanh.",
            "answer": [
                [0, 1, 0, 1, 0],
                [0, 0, 0, 0, 0],
                [0, 0, 1, 0, 0],
                [1, 0, 0, 0, 1],
                [0, 1, 1, 1, 0],
            ],
            "difficulty": "easy",
            "pack": "Starter",
            "is_favorite": False,
            "published": True,
        },
        {
            "id": "arrow-6x5",
            "name": "Arrow 6x5",
            "description": "Mũi tên hướng lên trên bảng hình chữ nhật 6 hàng × 5 cột.",
            "answer": [
                [0, 0, 1, 0, 0],
                [0, 1, 1, 1, 0],
                [1, 1, 1, 1, 1],
                [0, 0, 1, 0, 0],
                [0, 0, 1, 0, 0],
                [0, 0, 1, 0, 0],
            ],
            "difficulty": "medium",
            "pack": "Geometry",
            "is_favorite": False,
            "published": True,
        },
    ]
    built: list[dict[str, Any]] = []
    for sample in raw_samples:
        clues = ClueGenerator.generate_clues(BoardManager.from_binary_grid(sample["answer"]))
        built.append({**sample, **clues})
    return built


class LevelManager:
    """Persistent JSON manager for Nonogram levels."""

    def __init__(self, storage_dir: Path | str | None = None, seed_defaults: bool = True) -> None:
        if storage_dir is None:
            storage_dir = Path(__file__).resolve().parents[2] / "data" / "levels"
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        if seed_defaults:
            self.ensure_default_levels()

    def _level_path(self, level_id: str) -> Path:
        if not isinstance(level_id, str) or not _ID_PATTERN.match(level_id):
            raise LevelValidationError(
                "Level ID must be 1-64 characters using only letters, digits, '-' or '_'."
            )
        return self.storage_dir / f"{level_id}.json"

    def ensure_default_levels(self) -> None:
        if list(self.storage_dir.glob("*.json")):
            return
        for sample in _default_sample_levels():
            self.create_level(sample)

    @staticmethod
    def validate_level_payload(payload: dict[str, Any], compat_zero: bool = True) -> dict[str, Any]:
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

        description = str(payload.get("description", "")).strip()
        difficulty = str(payload.get("difficulty", "easy")).strip().lower()
        if difficulty not in _VALID_DIFFICULTIES:
            raise LevelValidationError(f"Unsupported difficulty '{difficulty}'. Allowed: {_VALID_DIFFICULTIES}")

        pack = str(payload.get("pack", "Custom")).strip() or "Custom"
        is_favorite = bool(payload.get("is_favorite", False))
        published = bool(payload.get("published", True))

        width = payload.get("width")
        height = payload.get("height")
        rows = payload.get("rows")
        columns = payload.get("columns")

        try:
            validated_puzzle = ClueValidator.validate_clues(
                width=width,
                height=height,
                rows=rows,
                columns=columns,
                compat_zero=compat_zero,
            )
        except ClueValidationError as exc:
            raise LevelValidationError(str(exc)) from exc

        answer = payload.get("answer")
        normalized_answer = None
        if answer is not None:
            if not isinstance(answer, list) or len(answer) != validated_puzzle["height"]:
                raise LevelValidationError("Answer row count must match puzzle height.")
            normalized_answer = []
            for r_idx, arow in enumerate(answer):
                if not isinstance(arow, list) or len(arow) != validated_puzzle["width"]:
                    raise LevelValidationError(f"Answer row {r_idx} width mismatch.")
                clean_row: list[int] = []
                for cell in arow:
                    if isinstance(cell, bool) or cell not in (0, 1):
                        raise LevelValidationError("Answer grid cells must be integers 0 or 1.")
                    clean_row.append(cell)
                normalized_answer.append(clean_row)

        try:
            scoring = ScoringConfig.from_dict(payload.get("scoring")).to_dict()
        except (TypeError, ValueError) as exc:
            raise LevelValidationError(f"Invalid scoring configuration: {exc}") from exc

        hidden_clues_enabled = bool(payload.get("hidden_clues_enabled", False))
        raw_threshold = payload.get("hidden_reveal_threshold", 3)
        if isinstance(raw_threshold, bool) or not isinstance(raw_threshold, int) or raw_threshold < 1:
            raise LevelValidationError("hidden_reveal_threshold must be an integer >= 1.")

        raw_hidden_rows = payload.get("hidden_rows") or []
        raw_hidden_cols = payload.get("hidden_columns") or []
        if not isinstance(raw_hidden_rows, list) or not isinstance(raw_hidden_cols, list):
            raise LevelValidationError("hidden_rows and hidden_columns must be lists of integers.")

        hidden_rows = sorted({
            int(r) for r in raw_hidden_rows
            if not isinstance(r, bool) and isinstance(r, int) and 0 <= r < validated_puzzle["height"]
        })
        hidden_columns = sorted({
            int(c) for c in raw_hidden_cols
            if not isinstance(c, bool) and isinstance(c, int) and 0 <= c < validated_puzzle["width"]
        })

        now = _utc_now_iso()
        return {
            "id": level_id,
            "name": name,
            "description": description,
            "width": validated_puzzle["width"],
            "height": validated_puzzle["height"],
            "rows": validated_puzzle["rows"],
            "columns": validated_puzzle["columns"],
            "answer": normalized_answer,
            "difficulty": difficulty,
            "pack": pack,
            "is_favorite": is_favorite,
            "published": published,
            "scoring": scoring,
            "hidden_clues_enabled": hidden_clues_enabled,
            "hidden_reveal_threshold": raw_threshold,
            "hidden_rows": hidden_rows,
            "hidden_columns": hidden_columns,
            "created_at": payload.get("created_at") or now,
            "updated_at": now,
        }

    def _read_file(self, path: Path) -> dict[str, Any]:
        with path.open("r", encoding="utf-8") as fh:
            return json.load(fh)

    def _write_file(self, path: Path, data: dict[str, Any]) -> None:
        with path.open("w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)

    def list_levels(
        self,
        query: str | None = None,
        difficulty: str | None = None,
        pack: str | None = None,
        favorite_only: bool = False,
    ) -> list[dict[str, Any]]:
        levels: list[dict[str, Any]] = []
        q = query.strip().lower() if query else ""
        for path in sorted(self.storage_dir.glob("*.json")):
            try:
                lvl = self._read_file(path)
            except (OSError, json.JSONDecodeError):
                continue
            if difficulty and difficulty != "all" and lvl.get("difficulty") != difficulty:
                continue
            if pack and pack != "all" and lvl.get("pack") != pack:
                continue
            if favorite_only and not lvl.get("is_favorite", False):
                continue
            if q and q not in lvl.get("name", "").lower() and q not in lvl.get("id", "").lower():
                continue
            levels.append(lvl)
        levels.sort(key=lambda item: item.get("id", ""))
        return levels

    def get_level(self, level_id: str) -> dict[str, Any]:
        path = self._level_path(level_id)
        if not path.exists():
            raise LevelNotFoundError(f"Level '{level_id}' does not exist.")
        return self._read_file(path)

    def create_level(self, payload: dict[str, Any]) -> dict[str, Any]:
        normalized = self.validate_level_payload(payload)
        path = self._level_path(normalized["id"])
        if path.exists():
            raise LevelValidationError(f"Level ID '{normalized['id']}' already exists.")
        now = _utc_now_iso()
        normalized["created_at"] = now
        normalized["updated_at"] = now
        self._write_file(path, normalized)
        return normalized

    def update_level(self, level_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        old_path = self._level_path(level_id)
        if not old_path.exists():
            raise LevelNotFoundError(f"Level '{level_id}' does not exist.")
        existing = self._read_file(old_path)
        merged = dict(payload)
        if not merged.get("id"):
            merged["id"] = level_id
        merged["created_at"] = existing.get("created_at") or _utc_now_iso()
        normalized = self.validate_level_payload(merged)
        new_path = self._level_path(normalized["id"])
        if new_path != old_path and new_path.exists():
            raise LevelValidationError(f"Target level ID '{normalized['id']}' already exists.")
        self._write_file(new_path, normalized)
        if new_path != old_path and old_path.exists():
            old_path.unlink()
        return normalized

    def copy_level(
        self,
        level_id: str,
        new_id: str | None = None,
        new_name: str | None = None,
    ) -> dict[str, Any]:
        source = self.get_level(level_id)
        candidate_id = new_id.strip() if new_id else ""
        if not candidate_id:
            suffix = 1
            while True:
                candidate = f"{level_id}-copy-{suffix}"
                if not (self.storage_dir / f"{candidate}.json").exists():
                    candidate_id = candidate
                    break
                suffix += 1
        copied = dict(source)
        copied["id"] = candidate_id
        copied["name"] = new_name.strip() if new_name else f"{source['name']} (Copy)"
        copied.pop("created_at", None)
        copied.pop("updated_at", None)
        return self.create_level(copied)

    def delete_level(self, level_id: str) -> None:
        path = self._level_path(level_id)
        if not path.exists():
            raise LevelNotFoundError(f"Level '{level_id}' does not exist.")
        path.unlink()

    def export_level_json(self, level_id: str) -> str:
        return json.dumps(self.get_level(level_id), ensure_ascii=False, indent=2)

    def export_batch_json(self) -> str:
        return json.dumps({"levels": self.list_levels()}, ensure_ascii=False, indent=2)

    def import_json(self, raw_json: str, overwrite: bool = False) -> list[dict[str, Any]]:
        if not isinstance(raw_json, str) or not raw_json.strip():
            raise LevelValidationError("JSON input cannot be empty.")
        try:
            parsed = json.loads(raw_json)
        except json.JSONDecodeError as exc:
            raise LevelValidationError(f"Invalid JSON syntax: {exc}") from exc

        items = parsed["levels"] if isinstance(parsed, dict) and isinstance(parsed.get("levels"), list) else [parsed]
        saved: list[dict[str, Any]] = []
        for item in items:
            normalized = self.validate_level_payload(item, compat_zero=True)
            path = self._level_path(normalized["id"])
            if path.exists():
                if not overwrite:
                    raise LevelValidationError(
                        f"Level ID '{normalized['id']}' already exists. Enable overwrite or change ID."
                    )
                saved.append(self.update_level(normalized["id"], normalized))
            else:
                saved.append(self.create_level(normalized))
        return saved
