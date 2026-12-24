"""Phase 8 — LevelManager distinguishing Built-in Presets, Custom Levels, and Creator Maps.

- Built-in Presets & Starter Levels: read-only definitions.
- Custom Levels (`data/custom_levels/{id}.json`): full CRUD with input validation & path traversal guard.
- Creator Maps (`data/levels/{id}.json` via untouched `CreatorStorage`): read & launch cleanly;
  published Creator maps cannot be overwritten or deleted unless `overwrite_published=True` is explicit.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .board_model import BoardModel, BoardValidationError, DifficultyPreset, FirstClickMode
from .creator_manager import CreatorMapNotFoundError, CreatorStorage, validate_creator_board
from .persistence_utils import atomic_write_json, get_data_root, get_file_lock, safe_read_json


class LevelNotFoundError(FileNotFoundError):
    """Raised when a requested level ID does not exist."""


class LevelValidationError(BoardValidationError):
    """Raised when level input is invalid or unsafe."""


class LevelProtectedError(PermissionError):
    """Raised when attempting to overwrite/delete a read-only preset or published Creator map."""


_VALID_LEVEL_ID = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _builtin_entries() -> list[dict[str, Any]]:
    return [
        {
            "id": "preset-beginner",
            "name": "Beginner (Chuẩn 9×9)",
            "description": "Bảng chuẩn 9×9 với 10 mìn, sinh ngẫu nhiên an toàn 3×3.",
            "category": "preset",
            "width": 9,
            "height": 9,
            "mineCount": 10,
            "difficulty": DifficultyPreset.BEGINNER.value,
            "playMode": "random",
            "firstClickMode": FirstClickMode.SAFE_ZERO_REGION.value,
            "minePositions": None,
            "startCell": None,
            "solvabilityMode": "CLASSIC_RANDOM",
            "published": True,
            "readonly": True,
        },
        {
            "id": "preset-intermediate",
            "name": "Intermediate (Chuẩn 16×16)",
            "description": "Bảng chuẩn 16×16 với 40 mìn, sinh ngẫu nhiên an toàn 3×3.",
            "category": "preset",
            "width": 16,
            "height": 16,
            "mineCount": 40,
            "difficulty": DifficultyPreset.INTERMEDIATE.value,
            "playMode": "random",
            "firstClickMode": FirstClickMode.SAFE_ZERO_REGION.value,
            "minePositions": None,
            "startCell": None,
            "solvabilityMode": "CLASSIC_RANDOM",
            "published": True,
            "readonly": True,
        },
        {
            "id": "preset-expert",
            "name": "Expert (Chuẩn 30×16)",
            "description": "Bảng chuẩn 30×16 với 99 mìn, sinh ngẫu nhiên an toàn 3×3.",
            "category": "preset",
            "width": 30,
            "height": 16,
            "mineCount": 99,
            "difficulty": DifficultyPreset.EXPERT.value,
            "playMode": "random",
            "firstClickMode": FirstClickMode.SAFE_ZERO_REGION.value,
            "minePositions": None,
            "startCell": None,
            "solvabilityMode": "CLASSIC_RANDOM",
            "published": True,
            "readonly": True,
        },
        {
            "id": "builtin-logic-starter-7x7",
            "name": "Logic Starter 7×7 (Fixed)",
            "description": "Màn cố định giải thuần suy luận không cần đoán, xuất phát tại (3, 3).",
            "category": "builtin",
            "width": 7,
            "height": 7,
            "mineCount": 6,
            "difficulty": DifficultyPreset.CUSTOM.value,
            "playMode": "fixed",
            "firstClickMode": FirstClickMode.SAFE_ZERO_REGION.value,
            "minePositions": [[0, 0], [0, 6], [1, 5], [5, 1], [6, 0], [6, 6]],
            "startCell": [3, 3],
            "solvabilityMode": "LOGIC_SOLVABLE",
            "published": True,
            "readonly": True,
        },
    ]


class LevelManager:
    """Unified catalog + Custom Level CRUD respecting Creator published protections."""

    def __init__(self, data_dir: str | Path | None = None) -> None:
        self.root = get_data_root(data_dir)
        self.custom_dir = self.root / "custom_levels"
        self.custom_dir.mkdir(parents=True, exist_ok=True)
        self.creator_storage = CreatorStorage(data_dir=self.root)
        self._builtins = {item["id"]: item for item in _builtin_entries()}

    def _resolve_custom_path(self, level_id: str) -> Path:
        clean = str(level_id).strip()
        if not _VALID_LEVEL_ID.match(clean):
            raise LevelValidationError(
                "Level id chỉ được chứa chữ cái, chữ số, gạch dưới hoặc gạch ngang (1–64 ký tự)."
            )
        return self.custom_dir / f"{clean}.json"

    def list_levels(self) -> dict[str, list[dict[str, Any]]]:
        presets_and_builtins = [
            {k: v for k, v in item.items() if k != "minePositions"}
            for item in self._builtins.values()
        ]

        custom_levels: list[dict[str, Any]] = []
        for fp in sorted(self.custom_dir.glob("*.json")):
            data, corrupted = safe_read_json(fp, dict)
            if corrupted or not data:
                continue
            custom_levels.append(
                {
                    "id": data.get("id", fp.stem),
                    "name": data.get("name", fp.stem),
                    "description": data.get("description", ""),
                    "category": "custom",
                    "width": data.get("width"),
                    "height": data.get("height"),
                    "mineCount": data.get("mineCount"),
                    "difficulty": data.get("difficulty", "custom"),
                    "playMode": data.get("playMode", "fixed" if data.get("minePositions") is not None else "random"),
                    "firstClickMode": data.get("firstClickMode", FirstClickMode.SAFE_ZERO_REGION.value),
                    "startCell": data.get("startCell"),
                    "solvabilityMode": data.get("solvabilityMode", "CLASSIC_RANDOM"),
                    "published": bool(data.get("published", False)),
                    "readonly": False,
                    "updatedAt": data.get("updatedAt"),
                }
            )
        custom_levels.sort(key=lambda x: str(x.get("updatedAt") or ""), reverse=True)

        creator_maps: list[dict[str, Any]] = []
        for m in self.creator_storage.list_maps():
            creator_maps.append(
                {
                    **m,
                    "category": "creator",
                    "playMode": "fixed",
                    "readonly": bool(m.get("published", False)),
                }
            )

        all_items = presets_and_builtins + custom_levels + creator_maps
        return {
            "presets": presets_and_builtins,
            "customLevels": custom_levels,
            "creatorMaps": creator_maps,
            "levels": all_items,
        }

    def get_level(self, level_id: str, *, include_layout: bool = True) -> dict[str, Any]:
        clean = str(level_id).strip()
        if not _VALID_LEVEL_ID.match(clean):
            raise LevelValidationError(
                "Level id chỉ được chứa chữ cái, chữ số, gạch dưới hoặc gạch ngang (1–64 ký tự)."
            )

        if clean in self._builtins:
            item = dict(self._builtins[clean])
            if not include_layout:
                item.pop("minePositions", None)
            return item

        custom_path = self.custom_dir / f"{clean}.json"
        if custom_path.exists():
            data, corrupted = safe_read_json(custom_path, dict)
            if corrupted or not data:
                raise LevelValidationError(f"Custom level '{clean}' file is corrupted.")
            out = dict(data)
            out["category"] = "custom"
            if not include_layout:
                out.pop("minePositions", None)
            return out

        try:
            cmap = self.creator_storage.load_map(clean)
            out = {
                **cmap,
                "category": "creator",
                "playMode": "fixed",
                "readonly": bool(cmap.get("published", False)),
            }
            if not include_layout:
                out.pop("minePositions", None)
            return out
        except CreatorMapNotFoundError as exc:
            raise LevelNotFoundError(f"Level '{clean}' not found.") from exc

    def create_custom_level(self, payload: dict[str, Any]) -> dict[str, Any]:
        raw_id = str(payload.get("id") or "").strip()
        if not raw_id:
            slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", str(payload.get("name") or "level").lower()).strip("-")
            raw_id = f"custom-{slug or 'lvl'}-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
        path = self._resolve_custom_path(raw_id)

        if path.stem in self._builtins:
            raise LevelProtectedError(f"Không thể dùng ID trùng với Built-in preset '{path.stem}'.")
        if path.exists():
            raise LevelValidationError(f"Custom level '{path.stem}' đã tồn tại.")

        # Also check Creator maps so a published Creator map is never shadowed or overwritten silently
        creator_path = self.creator_storage.levels_dir / f"{path.stem}.json"
        if creator_path.exists():
            c_data = self.creator_storage.load_map(path.stem)
            if c_data.get("published") and not payload.get("overwritePublished", False):
                raise LevelProtectedError(
                    f"ID '{path.stem}' thuộc bản đồ Creator đã xuất bản; cần xác nhận overwritePublished=true."
                )

        record = self._validate_and_build_custom_record(path.stem, payload, existing_created=None)
        lock = get_file_lock(path)
        with lock:
            atomic_write_json(path, record)
        return record

    def update_custom_level(self, level_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        path = self._resolve_custom_path(level_id)
        if path.stem in self._builtins:
            raise LevelProtectedError(f"Built-in preset '{path.stem}' là chỉ đọc, không thể sửa.")

        creator_path = self.creator_storage.levels_dir / f"{path.stem}.json"
        if not path.exists() and creator_path.exists():
            c_data = self.creator_storage.load_map(path.stem)
            if c_data.get("published") and not payload.get("overwritePublished", False):
                raise LevelProtectedError(
                    f"Không được ghi đè bản đồ Creator đã xuất bản '{path.stem}' khi chưa bật overwritePublished=true."
                )
            # If explicit overwritePublished=True on creator map, delegate safely through CreatorStorage
            merged = {**c_data, **payload, "id": path.stem}
            return self.creator_storage.save_map(merged)

        if not path.exists():
            raise LevelNotFoundError(f"Custom level '{path.stem}' not found.")

        lock = get_file_lock(path)
        with lock:
            existing, corrupted = safe_read_json(path, dict)
            if corrupted:
                existing = {}
            if existing.get("published") and not payload.get("overwritePublished", False):
                raise LevelProtectedError(
                    f"Custom level '{path.stem}' đã xuất bản; đặt overwritePublished=true để cập nhật."
                )
            merged = {**existing, **payload, "id": path.stem}
            record = self._validate_and_build_custom_record(
                path.stem,
                merged,
                existing_created=existing.get("createdAt"),
            )
            atomic_write_json(path, record)
            return record

    def delete_level(self, level_id: str, *, overwrite_published: bool = False) -> None:
        clean = str(level_id).strip()
        if not _VALID_LEVEL_ID.match(clean):
            raise LevelValidationError(
                "Level id chỉ được chứa chữ cái, chữ số, gạch dưới hoặc gạch ngang (1–64 ký tự)."
            )
        if clean in self._builtins:
            raise LevelProtectedError(f"Built-in preset '{clean}' không thể xóa.")

        custom_path = self.custom_dir / f"{clean}.json"
        if custom_path.exists():
            lock = get_file_lock(custom_path)
            with lock:
                existing, _ = safe_read_json(custom_path, dict)
                if existing.get("published") and not overwrite_published:
                    raise LevelProtectedError(
                        f"Level '{clean}' đã xuất bản; cần overwritePublished=true để xóa."
                    )
                custom_path.unlink()
            return

        creator_path = self.creator_storage.levels_dir / f"{clean}.json"
        if creator_path.exists():
            c_data = self.creator_storage.load_map(clean)
            if c_data.get("published") and not overwrite_published:
                raise LevelProtectedError(
                    f"Không thể xóa bản đồ Creator đã xuất bản '{clean}' nếu chưa xác nhận overwritePublished=true."
                )
            self.creator_storage.delete_map(clean)
            return

        raise LevelNotFoundError(f"Level '{clean}' not found.")

    def _validate_and_build_custom_record(
        self,
        level_id: str,
        payload: dict[str, Any],
        *,
        existing_created: str | None,
    ) -> dict[str, Any]:
        width = int(payload["width"])
        height = int(payload["height"])
        mine_count = int(payload["mineCount"])
        mine_positions = payload.get("minePositions")
        start_cell = payload.get("startCell")
        first_click_mode = str(payload.get("firstClickMode") or FirstClickMode.SAFE_ZERO_REGION.value)
        play_mode = str(payload.get("playMode") or ("fixed" if mine_positions is not None else "random")).lower()
        published = bool(payload.get("published", False))

        if mine_positions is not None:
            verdict = validate_creator_board(
                width=width,
                height=height,
                mine_count=mine_count,
                mine_positions=mine_positions,
                start_cell=start_cell,
                first_click_mode=first_click_mode,
                published=published,
                allow_first_click_relocation=False,
                check_logic_solvable=False,
            )
            if not verdict["valid"]:
                raise LevelValidationError("; ".join(verdict["errors"]))
            normalized_mines = sorted([[int(r), int(c)] for r, c in mine_positions])
            normalized_start = verdict["startCell"]
            f_mode = verdict["firstClickMode"]
        else:
            # Random custom template
            BoardModel(width, height, mine_count)
            normalized_mines = None
            normalized_start = None
            f_mode = FirstClickMode(first_click_mode).value
            if play_mode == "fixed":
                raise LevelValidationError("Fixed level requires explicit minePositions.")

        now = _utc_now_iso()
        return {
            "id": level_id,
            "name": str(payload.get("name") or level_id).strip() or level_id,
            "description": str(payload.get("description") or "").strip(),
            "category": "custom",
            "width": width,
            "height": height,
            "mineCount": mine_count,
            "difficulty": str(payload.get("difficulty") or "custom").lower(),
            "playMode": play_mode,
            "seed": payload.get("seed"),
            "minePositions": normalized_mines,
            "startCell": normalized_start,
            "firstClickMode": f_mode,
            "solvabilityMode": str(payload.get("solvabilityMode") or "CLASSIC_RANDOM"),
            "published": published,
            "createdAt": existing_created or now,
            "updatedAt": now,
        }
