"""PuzzleValidator: parses Text (Rows:/Columns:) and JSON inputs into canonical puzzles."""

from __future__ import annotations

import json
import re
from typing import Any, Sequence

from .board_manager import BoardManager
from .clue_validator import ClueValidationError, ClueValidator


class PuzzleValidationError(ValueError):
    """Raised when a puzzle text/JSON input or full board validation fails."""


_SECTION_RE = re.compile(r"^\s*(rows|columns)\s*:\s*(.*)$", re.IGNORECASE)


class PuzzleValidator:
    """Parses and validates Nonogram text/JSON specifications and complete solutions."""

    @staticmethod
    def _parse_text_clue_line(raw: str, block_name: str, line_num: int) -> list[int]:
        stripped = raw.strip()
        if stripped in ("", ".", "0", "[]"):
            return []

        tokens = [tok for tok in re.split(r"[\s,]+", stripped) if tok != ""]
        if not tokens:
            return []

        if len(tokens) == 1 and tokens[0] == "0":
            return []

        values: list[int] = []
        for tok in tokens:
            if not re.fullmatch(r"\d+", tok):
                raise PuzzleValidationError(
                    f"Invalid token '{tok}' in {block_name} line {line_num}. "
                    "Only positive integers separated by space or comma (or '.', '0', '[]') are allowed."
                )
            num = int(tok)
            if num <= 0:
                raise PuzzleValidationError(
                    f"Clue value must be >= 1 when combined with other groups (got {num} in {block_name} line {line_num})."
                )
            values.append(num)
        return values

    @classmethod
    def parse_text_input(cls, text: str) -> dict[str, Any]:
        """Parse 'Rows:' and 'Columns:' blocks into canonical {width, height, rows, columns}."""
        if not isinstance(text, str) or not text.strip():
            raise PuzzleValidationError("Text input cannot be empty.")

        lines = text.replace("\r\n", "\n").split("\n")
        sections: dict[str, list[str]] = {}
        current_key: str | None = None

        for raw_line in lines:
            match = _SECTION_RE.match(raw_line)
            if match:
                key = match.group(1).lower()
                if key in sections:
                    raise PuzzleValidationError(f"Duplicate '{key}:' section header.")
                sections[key] = []
                current_key = key
                remainder = match.group(2).strip()
                if remainder:
                    sections[key].append(remainder)
                continue

            if current_key is None:
                if raw_line.strip() == "":
                    continue
                raise PuzzleValidationError(
                    "Text input must start with 'Rows:' or 'Columns:' section header."
                )
            sections[current_key].append(raw_line)

        if "rows" not in sections or "columns" not in sections:
            raise PuzzleValidationError("Text input must contain both 'Rows:' and 'Columns:' sections.")

        def trim_boundary_blanks(block_lines: list[str]) -> list[str]:
            start = 0
            end = len(block_lines)
            while start < end and block_lines[start].strip() == "":
                start += 1
            while end > start and block_lines[end - 1].strip() == "":
                end -= 1
            return block_lines[start:end]

        row_lines = trim_boundary_blanks(sections["rows"])
        col_lines = trim_boundary_blanks(sections["columns"])

        if not row_lines:
            raise PuzzleValidationError("'Rows:' section cannot be empty.")
        if not col_lines:
            raise PuzzleValidationError("'Columns:' section cannot be empty.")

        parsed_rows = [
            cls._parse_text_clue_line(line, "Rows", idx + 1)
            for idx, line in enumerate(row_lines)
        ]
        parsed_cols = [
            cls._parse_text_clue_line(line, "Columns", idx + 1)
            for idx, line in enumerate(col_lines)
        ]

        try:
            return ClueValidator.validate_clues(
                width=len(parsed_cols),
                height=len(parsed_rows),
                rows=parsed_rows,
                columns=parsed_cols,
                compat_zero=False,
            )
        except ClueValidationError as exc:
            raise PuzzleValidationError(str(exc)) from exc

    @classmethod
    def validate_json_input(
        cls,
        payload: dict[str, Any] | str,
        compat_zero: bool = True,
    ) -> dict[str, Any]:
        if isinstance(payload, str):
            try:
                data = json.loads(payload)
            except json.JSONDecodeError as exc:
                raise PuzzleValidationError(f"Invalid JSON syntax: {exc}") from exc
        elif isinstance(payload, dict):
            data = payload
        else:
            raise PuzzleValidationError("Puzzle JSON payload must be a JSON object or string.")

        for field in ("width", "height", "rows", "columns"):
            if field not in data:
                raise PuzzleValidationError(f"Missing required field '{field}' in puzzle JSON.")

        try:
            return ClueValidator.validate_clues(
                width=data["width"],
                height=data["height"],
                rows=data["rows"],
                columns=data["columns"],
                compat_zero=compat_zero,
            )
        except ClueValidationError as exc:
            raise PuzzleValidationError(str(exc)) from exc

    @staticmethod
    def validate_board_against_clues(
        board: BoardManager,
        rows: Sequence[Sequence[int]],
        columns: Sequence[Sequence[int]],
    ) -> bool:
        if board.height != len(rows) or board.width != len(columns):
            return False
        if not board.is_fully_determined():
            return False
        for r in range(board.height):
            if not ClueValidator.validate_row(board, r, rows[r]):
                return False
        for c in range(board.width):
            if not ClueValidator.validate_column(board, c, columns[c]):
                return False
        return True
