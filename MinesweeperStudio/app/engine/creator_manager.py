"""CreatorValidator & CreatorStorage: validation and Save/Load persistence for authored maps (Phase 4)."""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

from .board_generator import check_zero_guess_logic_solvable
from .board_model import (
    BoardModel,
    BoardValidationError,
    DifficultyPreset,
    FirstClickMode,
)


class CreatorMapNotFoundError(FileNotFoundError):
    """Raised when a saved Creator map ID does not exist."""


class CreatorValidationError(BoardValidationError):
    """Raised when saving an invalid authored map or unsafe map ID."""


_VALID_MAP_ID = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _infer_difficulty(width: int, height: int, mine_count: int) -> str:
    if (width, height, mine_count) == (9, 9, 10):
        return DifficultyPreset.BEGINNER.value
    if (width, height, mine_count) == (16, 16, 40):
        return DifficultyPreset.INTERMEDIATE.value
    if (width, height, mine_count) == (30, 16, 99):
        return DifficultyPreset.EXPERT.value
    return DifficultyPreset.CUSTOM.value


def validate_creator_board(
    *,
    width: int,
    height: int,
    mine_count: int,
    mine_positions: Sequence[Sequence[int]],
    start_cell: Sequence[int] | None = None,
    first_click_mode: FirstClickMode | str = FirstClickMode.SAFE_ZERO_REGION,
    published: bool = False,
    allow_first_click_relocation: bool = False,
    check_logic_solvable: bool = False,
) -> dict[str, Any]:
    """Validate an authored Minesweeper board without mutating its layout."""
    errors: list[str] = []
    warnings: list[str] = []

    f_mode = (
        first_click_mode
        if isinstance(first_click_mode, FirstClickMode)
        else FirstClickMode(str(first_click_mode).strip().upper())
    )

    if published and allow_first_click_relocation:
        errors.append("Fixed Published Level không được bật allowFirstClickRelocation.")

    board: BoardModel | None = None
    try:
        board = BoardModel(width, height, mine_count, mine_positions=mine_positions)
    except BoardValidationError as exc:
        errors.append(str(exc))

    normalized_start: list[int] | None = None
    logic_result: dict[str, Any] | None = None

    if board is not None:
        if start_cell is None:
            if published:
                errors.append("Fixed Published Level bắt buộc phải có startCell an toàn.")
            else:
                warnings.append("Chưa chọn startCell; cần startCell để kiểm tra Logic Solvable hoặc xuất bản.")
        else:
            if not isinstance(start_cell, (tuple, list)) or len(start_cell) != 2:
                errors.append("startCell phải là cặp tọa độ [row, col].")
            else:
                sr, sc = start_cell[0], start_cell[1]
                if isinstance(sr, bool) or isinstance(sc, bool) or not isinstance(sr, int) or not isinstance(sc, int):
                    errors.append("Tọa độ startCell phải là số nguyên.")
                elif not board.in_bounds(sr, sc):
                    errors.append(f"startCell ({sr}, {sc}) nằm ngoài bảng {width}×{height}.")
                else:
                    normalized_start = [sr, sc]
                    if board.is_mine(sr, sc):
                        errors.append(f"startCell ({sr}, {sc}) không được trùng ô có mìn.")
                    elif (
                        f_mode == FirstClickMode.SAFE_ZERO_REGION
                        and not allow_first_click_relocation
                        and board.get_adjacent_mine_count(sr, sc) != 0
                    ):
                        msg = (
                            f"startCell ({sr}, {sc}) có {board.get_adjacent_mine_count(sr, sc)} mìn lân cận, "
                            "không tạo được vùng 0 theo SAFE_ZERO_REGION (không tự động hạ xuống SAFE_CELL)."
                        )
                        if published:
                            errors.append(msg)
                        else:
                            warnings.append(msg)

        if check_logic_solvable and not errors:
            if normalized_start is None:
                errors.append("Cần chọn startCell an toàn để kiểm tra Logic Solvable.")
            else:
                logic_result = check_zero_guess_logic_solvable(board, normalized_start)
                if not logic_result["logicSolvable"]:
                    warnings.append(
                        f"Bản đồ hiện chưa giải thuần suy luận được từ startCell ({logic_result['reason']})."
                    )

    adjacent_counts = board.adjacent_counts if board is not None else []
    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "width": width,
        "height": height,
        "mineCount": mine_count,
        "actualMines": len(mine_positions),
        "startCell": normalized_start,
        "firstClickMode": f_mode.value,
        "published": bool(published),
        "allowFirstClickRelocation": bool(allow_first_click_relocation),
        "logicSolvable": logic_result["logicSolvable"] if logic_result else None,
        "techniquesDetected": logic_result["techniquesUsed"] if logic_result else [],
        "stepsCount": logic_result["stepsCount"] if logic_result else None,
        "adjacentCounts": adjacent_counts,
    }


class CreatorStorage:
    """JSON file storage for Creator maps under `data/levels/` (`MINESWEEPER_DATA_DIR` override)."""

    def __init__(self, data_dir: str | Path | None = None) -> None:
        env_dir = os.environ.get("MINESWEEPER_DATA_DIR")
        root = Path(data_dir or env_dir or (Path(__file__).resolve().parents[2] / "data"))
        self.levels_dir = root / "levels"
        self.levels_dir.mkdir(parents=True, exist_ok=True)

    def _resolve_path(self, map_id: str) -> Path:
        clean = str(map_id).strip()
        if not _VALID_MAP_ID.match(clean):
            raise CreatorValidationError(
                "Map id chỉ được chứa chữ cái, chữ số, gạch dưới hoặc gạch ngang (1–64 ký tự)."
            )
        return self.levels_dir / f"{clean}.json"

    def save_map(self, payload: dict[str, Any]) -> dict[str, Any]:
        raw_id = str(payload.get("id") or "").strip()
        if not raw_id:
            slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", str(payload.get("name") or "custom-map").lower()).strip("-")
            raw_id = f"{slug or 'map'}-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
        path = self._resolve_path(raw_id)

        width = int(payload["width"])
        height = int(payload["height"])
        mine_count = int(payload["mineCount"])
        mine_positions = [list(pos) for pos in payload["minePositions"]]
        start_cell = list(payload["startCell"]) if payload.get("startCell") is not None else None
        first_click_mode = str(payload.get("firstClickMode") or FirstClickMode.SAFE_ZERO_REGION.value)
        solvability_mode = str(payload.get("solvabilityMode") or "CLASSIC_RANDOM")
        published = bool(payload.get("published", False))
        allow_reloc = bool(payload.get("allowFirstClickRelocation", False))

        verdict = validate_creator_board(
            width=width,
            height=height,
            mine_count=mine_count,
            mine_positions=mine_positions,
            start_cell=start_cell,
            first_click_mode=first_click_mode,
            published=published,
            allow_first_click_relocation=allow_reloc,
            check_logic_solvable=(solvability_mode == "LOGIC_SOLVABLE"),
        )
        if not verdict["valid"]:
            raise CreatorValidationError("; ".join(verdict["errors"]))
        if solvability_mode == "LOGIC_SOLVABLE" and verdict["logicSolvable"] is False:
            raise CreatorValidationError(
                "Bản đồ khai báo LOGIC_SOLVABLE nhưng không thể giải thuần suy luận từ startCell."
            )

        existing_created = None
        if path.exists():
            try:
                existing_created = json.loads(path.read_text(encoding="utf-8")).get("createdAt")
            except Exception:
                existing_created = None

        now = _utc_now_iso()
        record = {
            "id": path.stem,
            "name": str(payload.get("name") or path.stem).strip() or path.stem,
            "description": str(payload.get("description") or "").strip(),
            "width": width,
            "height": height,
            "mineCount": mine_count,
            "difficulty": str(payload.get("difficulty") or _infer_difficulty(width, height, mine_count)),
            "seed": payload.get("seed"),
            "minePositions": sorted([[int(r), int(c)] for r, c in mine_positions]),
            "startCell": verdict["startCell"],
            "firstClickMode": verdict["firstClickMode"],
            "solvabilityMode": solvability_mode,
            "allowFirstClickRelocation": allow_reloc,
            "requiredTechniques": verdict["techniquesDetected"],
            "published": published,
            "createdAt": existing_created or now,
            "updatedAt": now,
        }
        path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        return record

    def load_map(self, map_id: str) -> dict[str, Any]:
        path = self._resolve_path(map_id)
        if not path.exists():
            raise CreatorMapNotFoundError(f"Creator map '{map_id}' not found.")
        return json.loads(path.read_text(encoding="utf-8"))

    def list_maps(self) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        for file_path in sorted(self.levels_dir.glob("*.json")):
            try:
                data = json.loads(file_path.read_text(encoding="utf-8"))
                items.append(
                    {
                        "id": data.get("id", file_path.stem),
                        "name": data.get("name", file_path.stem),
                        "description": data.get("description", ""),
                        "width": data.get("width"),
                        "height": data.get("height"),
                        "mineCount": data.get("mineCount"),
                        "difficulty": data.get("difficulty"),
                        "startCell": data.get("startCell"),
                        "firstClickMode": data.get("firstClickMode"),
                        "solvabilityMode": data.get("solvabilityMode"),
                        "published": bool(data.get("published", False)),
                        "allowFirstClickRelocation": bool(data.get("allowFirstClickRelocation", False)),
                        "requiredTechniques": data.get("requiredTechniques", []),
                        "updatedAt": data.get("updatedAt"),
                    }
                )
            except Exception:
                continue
        items.sort(key=lambda x: str(x.get("updatedAt") or ""), reverse=True)
        return items

    def delete_map(self, map_id: str) -> None:
        path = self._resolve_path(map_id)
        if not path.exists():
            raise CreatorMapNotFoundError(f"Creator map '{map_id}' not found.")
        path.unlink()
