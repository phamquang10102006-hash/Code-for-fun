"""SudokuValidator: validates placements, full boards, multi-error conflicts, and JSON/Text inputs."""

from __future__ import annotations

import json
import re
from enum import Enum
from typing import Any, Sequence

from .board_config import BoardConfig, BoardConfigError
from .sudoku_board import BoardValidationError, SudokuBoard


class ValidationCode(str, Enum):
    DUPLICATE_ROW = "DUPLICATE_ROW"
    DUPLICATE_COLUMN = "DUPLICATE_COLUMN"
    DUPLICATE_BOX = "DUPLICATE_BOX"
    INVALID_SYMBOL = "INVALID_SYMBOL"
    INVALID_GIVEN = "INVALID_GIVEN"
    INCOMPLETE_BOARD = "INCOMPLETE_BOARD"
    VALID_COMPLETED_BOARD = "VALID_COMPLETED_BOARD"


class SudokuValidationError(ValueError):
    """Raised when Sudoku JSON/Text/board structure fails validation."""


class SudokuValidator:
    """Performs placement validation, full multi-error board inspection, and canonical parsing."""

    @staticmethod
    def validate_placement(
        board: SudokuBoard,
        r: int,
        c: int,
        raw_value: Any,
        *,
        compat: bool = True,
    ) -> dict[str, Any]:
        """Check whether placing `raw_value` at `(r, c)` is legal without modifying `board`."""
        if not board.in_bounds(r, c):
            raise BoardValidationError(f"Coordinates ({r}, {c}) out of bounds.")

        codes: list[str] = []
        conflicts: list[dict[str, Any]] = []

        if board.is_given(r, c):
            codes.append(ValidationCode.INVALID_GIVEN.value)
            conflicts.append({
                "code": ValidationCode.INVALID_GIVEN.value,
                "r": r,
                "c": c,
                "message": f"Cell ({r + 1}, {c + 1}) is a fixed given cell and cannot be modified.",
            })
            return {
                "valid": False,
                "normalized_value": board.get_value(r, c),
                "codes": codes,
                "conflicts": conflicts,
                "conflicting_cells": [],
            }

        try:
            normalized = board.config.normalize_cell_value(raw_value, compat=compat)
        except BoardConfigError as exc:
            codes.append(ValidationCode.INVALID_SYMBOL.value)
            conflicts.append({
                "code": ValidationCode.INVALID_SYMBOL.value,
                "r": r,
                "c": c,
                "message": str(exc),
            })
            return {
                "valid": False,
                "normalized_value": None,
                "codes": codes,
                "conflicts": conflicts,
                "conflicting_cells": [],
            }

        # Empty cells (`None`) are never marked as duplicate or symbol errors.
        if normalized is None:
            return {
                "valid": True,
                "normalized_value": None,
                "codes": [],
                "conflicts": [],
                "conflicting_cells": [],
            }

        conflicting_coords: set[tuple[int, int]] = set()

        for pr, pc in board.get_row_coords(r):
            if (pr, pc) != (r, c) and board.get_value(pr, pc) == normalized:
                if ValidationCode.DUPLICATE_ROW.value not in codes:
                    codes.append(ValidationCode.DUPLICATE_ROW.value)
                conflicting_coords.add((pr, pc))
                conflicts.append({
                    "code": ValidationCode.DUPLICATE_ROW.value,
                    "r": pr,
                    "c": pc,
                    "symbol": normalized,
                    "message": f"Symbol '{normalized}' duplicates in row {r + 1}.",
                })

        for pr, pc in board.get_column_coords(c):
            if (pr, pc) != (r, c) and board.get_value(pr, pc) == normalized:
                if ValidationCode.DUPLICATE_COLUMN.value not in codes:
                    codes.append(ValidationCode.DUPLICATE_COLUMN.value)
                conflicting_coords.add((pr, pc))
                conflicts.append({
                    "code": ValidationCode.DUPLICATE_COLUMN.value,
                    "r": pr,
                    "c": pc,
                    "symbol": normalized,
                    "message": f"Symbol '{normalized}' duplicates in column {c + 1}.",
                })

        br, bc = board.get_box_coords(r, c)
        for pr, pc in board.get_box_cell_coords(br, bc):
            if (pr, pc) != (r, c) and board.get_value(pr, pc) == normalized:
                if ValidationCode.DUPLICATE_BOX.value not in codes:
                    codes.append(ValidationCode.DUPLICATE_BOX.value)
                conflicting_coords.add((pr, pc))
                conflicts.append({
                    "code": ValidationCode.DUPLICATE_BOX.value,
                    "r": pr,
                    "c": pc,
                    "box": [br, bc],
                    "symbol": normalized,
                    "message": f"Symbol '{normalized}' duplicates in box ({br + 1}, {bc + 1}).",
                })

        return {
            "valid": len(codes) == 0,
            "normalized_value": normalized,
            "codes": codes,
            "conflicts": conflicts,
            "conflicting_cells": sorted(conflicting_coords),
        }

    @staticmethod
    def validate_board(board: SudokuBoard) -> dict[str, Any]:
        """Inspect the entire board, collecting all conflicts and invalid symbols simultaneously."""
        codes: list[str] = []
        errors: list[dict[str, Any]] = []
        conflicting_coords: set[tuple[int, int]] = set()
        empty_count = 0

        def add_code(code: ValidationCode) -> None:
            if code.value not in codes:
                codes.append(code.value)

        # 1. Inspect symbols & emptiness
        for r in range(board.size):
            for c in range(board.size):
                val = board.cells[r][c].value
                if val is None:
                    empty_count += 1
                    continue
                if not isinstance(val, str) or val not in board.symbols:
                    add_code(ValidationCode.INVALID_SYMBOL)
                    conflicting_coords.add((r, c))
                    errors.append({
                        "code": ValidationCode.INVALID_SYMBOL.value,
                        "r": r,
                        "c": c,
                        "symbol": val,
                        "message": f"Invalid symbol {val!r} at ({r + 1}, {c + 1}).",
                    })

        def check_unit(coords: Sequence[tuple[int, int]], code: ValidationCode, unit_label: str) -> None:
            positions_by_sym: dict[str, list[tuple[int, int]]] = {}
            for r, c in coords:
                val = board.cells[r][c].value
                if val is None or val not in board.symbols:
                    continue
                positions_by_sym.setdefault(val, []).append((r, c))
            for sym, positions in positions_by_sym.items():
                if len(positions) > 1:
                    add_code(code)
                    for pr, pc in positions:
                        conflicting_coords.add((pr, pc))
                    errors.append({
                        "code": code.value,
                        "unit": unit_label,
                        "symbol": sym,
                        "cells": [[pr, pc] for pr, pc in positions],
                        "message": f"Duplicate '{sym}' in {unit_label}.",
                    })

        # 2. Check all rows
        for r in range(board.size):
            check_unit(board.get_row_coords(r), ValidationCode.DUPLICATE_ROW, f"row {r + 1}")

        # 3. Check all columns
        for c in range(board.size):
            check_unit(board.get_column_coords(c), ValidationCode.DUPLICATE_COLUMN, f"column {c + 1}")

        # 4. Check all boxes
        for br in range(board.boxes_per_col_stack):
            for bc in range(board.boxes_per_row_band):
                check_unit(
                    board.get_box_cell_coords(br, bc),
                    ValidationCode.DUPLICATE_BOX,
                    f"box ({br + 1}, {bc + 1})",
                )

        has_conflicts = len(errors) > 0
        completed = (not has_conflicts) and (empty_count == 0)
        if completed:
            codes = [ValidationCode.VALID_COMPLETED_BOARD.value]
            status = ValidationCode.VALID_COMPLETED_BOARD.value
        elif not has_conflicts:
            codes = [ValidationCode.INCOMPLETE_BOARD.value]
            status = ValidationCode.INCOMPLETE_BOARD.value
        else:
            status = codes[0]

        return {
            "valid": not has_conflicts,
            "completed": completed,
            "status": status,
            "codes": codes,
            "errors": errors,
            "conflicting_cells": sorted(conflicting_coords),
            "empty_count": empty_count,
            "filled_count": board.size * board.size - empty_count,
        }

    @classmethod
    def parse_json_input(
        cls,
        raw_or_dict: str | dict[str, Any],
        *,
        compat: bool = True,
    ) -> dict[str, Any]:
        """Parse and validate a JSON Sudoku board into canonical `{config, grid}`."""
        if isinstance(raw_or_dict, str):
            try:
                data = json.loads(raw_or_dict)
            except json.JSONDecodeError as exc:
                raise SudokuValidationError(f"Invalid JSON payload: {exc}") from exc
        elif isinstance(raw_or_dict, dict):
            data = raw_or_dict
        else:
            raise SudokuValidationError("JSON input must be a JSON object or string.")

        raw_grid = data.get("grid", data.get("puzzle"))
        if not isinstance(raw_grid, list) or len(raw_grid) == 0:
            raise SudokuValidationError("JSON input must contain a non-empty 'grid' array.")

        inferred_size = data.get("size") if "size" in data else len(raw_grid)
        config_payload = {
            "size": inferred_size,
            "boxRows": data.get("boxRows", data.get("box_rows")),
            "boxColumns": data.get("boxColumns", data.get("box_columns")),
            "symbols": data.get("symbols"),
        }
        try:
            config = BoardConfig.from_dict(config_payload)
        except BoardConfigError as exc:
            raise SudokuValidationError(str(exc)) from exc

        if len(raw_grid) != config.size:
            raise SudokuValidationError(
                f"Expected {config.size} rows in grid, got {len(raw_grid)}."
            )

        canonical_grid: list[list[str | None]] = []
        for r, row in enumerate(raw_grid):
            if not isinstance(row, list) or len(row) != config.size:
                raise SudokuValidationError(
                    f"Row {r + 1} must contain {config.size} elements."
                )
            norm_row: list[str | None] = []
            for c, val in enumerate(row):
                try:
                    norm_row.append(config.normalize_cell_value(val, compat=compat))
                except BoardConfigError as exc:
                    raise SudokuValidationError(
                        f"Cell ({r + 1}, {c + 1}) error [{ValidationCode.INVALID_SYMBOL.value}]: {exc}"
                    ) from exc
            canonical_grid.append(norm_row)

        return {"config": config, "grid": canonical_grid}

    @classmethod
    def parse_text_input(
        cls,
        text: str,
        *,
        size: int | None = None,
        config: BoardConfig | None = None,
        compat: bool = True,
    ) -> dict[str, Any]:
        """Parse text Sudoku rows (`0` or `.` -> `None`, `a–g` -> `A–G` for 16×16)."""
        if not isinstance(text, str) or not text.strip():
            raise SudokuValidationError("Text input cannot be empty.")

        lines = [line.strip() for line in text.replace("\r\n", "\n").split("\n") if line.strip()]
        if not lines:
            raise SudokuValidationError("Text input has no non-empty rows.")

        target_size = config.size if config is not None else (size if size is not None else len(lines))
        if config is None:
            try:
                config = BoardConfig.for_size(target_size)
            except BoardConfigError as exc:
                raise SudokuValidationError(str(exc)) from exc

        if len(lines) != config.size:
            raise SudokuValidationError(
                f"Expected {config.size} rows for {config.size}×{config.size} Sudoku, got {len(lines)}."
            )

        canonical_grid: list[list[str | None]] = []
        for r, line in enumerate(lines):
            if re.search(r"[\s,|;]", line):
                tokens = [t for t in re.split(r"[\s,|;]+", line) if t != ""]
            else:
                tokens = list(line)

            if len(tokens) != config.size:
                raise SudokuValidationError(
                    f"Row {r + 1} must have {config.size} symbols (got {len(tokens)})."
                )

            norm_row: list[str | None] = []
            for c, tok in enumerate(tokens):
                try:
                    norm_row.append(config.normalize_cell_value(tok, compat=compat))
                except BoardConfigError as exc:
                    raise SudokuValidationError(
                        f"Row {r + 1}, Column {c + 1} [{ValidationCode.INVALID_SYMBOL.value}]: {exc}"
                    ) from exc
            canonical_grid.append(norm_row)

        return {"config": config, "grid": canonical_grid}
