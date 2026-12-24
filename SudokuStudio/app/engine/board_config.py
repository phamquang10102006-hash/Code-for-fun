"""BoardConfig: size-agnostic configuration and unified symbol normalization for Sudoku."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Sequence


class BoardConfigError(ValueError):
    """Raised when a Sudoku board configuration or symbol definition is invalid."""


_CANONICAL_16X16_SYMBOLS: tuple[str, ...] = (
    "1", "2", "3", "4", "5", "6", "7", "8", "9",
    "A", "B", "C", "D", "E", "F", "G",
)


@dataclass(frozen=True)
class BoardConfig:
    """Dynamic Sudoku dimensions and valid symbol alphabet."""

    size: int
    box_rows: int
    box_columns: int
    symbols: tuple[str, ...]

    def __post_init__(self) -> None:
        if isinstance(self.size, bool) or not isinstance(self.size, int) or self.size < 1:
            raise BoardConfigError(f"size must be an integer >= 1 (got {self.size!r}).")
        if isinstance(self.box_rows, bool) or not isinstance(self.box_rows, int) or self.box_rows < 1:
            raise BoardConfigError(f"boxRows must be an integer >= 1 (got {self.box_rows!r}).")
        if (
            isinstance(self.box_columns, bool)
            or not isinstance(self.box_columns, int)
            or self.box_columns < 1
        ):
            raise BoardConfigError(
                f"boxColumns must be an integer >= 1 (got {self.box_columns!r})."
            )
        if self.size != self.box_rows * self.box_columns:
            raise BoardConfigError(
                f"size ({self.size}) must equal boxRows * boxColumns ({self.box_rows} * {self.box_columns})."
            )

        clean_syms: list[str] = []
        seen: set[str] = set()
        for sym in self.symbols:
            if not isinstance(sym, str):
                raise BoardConfigError(f"Each symbol must be a string (got {sym!r}).")
            tok = sym.strip()
            if not tok or tok in ("0", "."):
                raise BoardConfigError(
                    f"Symbol {sym!r} is reserved/empty and cannot be used as a Sudoku value."
                )
            if tok in seen:
                raise BoardConfigError(f"Duplicate symbol {tok!r} in BoardConfig.")
            seen.add(tok)
            clean_syms.append(tok)

        if len(clean_syms) != self.size:
            raise BoardConfigError(
                f"Expected {self.size} distinct symbols, got {len(clean_syms)}."
            )
        object.__setattr__(self, "symbols", tuple(clean_syms))

    @classmethod
    def for_size(cls, size: int) -> "BoardConfig":
        """Return standard configuration preset for 4×4, 9×9, or 16×16."""
        if size == 4:
            return cls(size=4, box_rows=2, box_columns=2, symbols=("1", "2", "3", "4"))
        if size == 9:
            return cls(
                size=9,
                box_rows=3,
                box_columns=3,
                symbols=("1", "2", "3", "4", "5", "6", "7", "8", "9"),
            )
        if size == 16:
            return cls(
                size=16,
                box_rows=4,
                box_columns=4,
                symbols=_CANONICAL_16X16_SYMBOLS,
            )
        raise BoardConfigError(
            f"No default preset for size={size}. Supported presets: 4, 9, 16; "
            "or pass explicit box_rows, box_columns, and symbols."
        )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "BoardConfig":
        """Build BoardConfig from canonical JSON keys (boxRows/boxColumns or box_rows/box_columns)."""
        if not isinstance(data, dict):
            raise BoardConfigError("Board configuration must be an object.")
        size = data.get("size")
        box_rows = data.get("boxRows", data.get("box_rows"))
        box_columns = data.get("boxColumns", data.get("box_columns"))
        raw_symbols = data.get("symbols")

        if size is not None and box_rows is None and box_columns is None and raw_symbols is None:
            return cls.for_size(size)

        if raw_symbols is None:
            preset = cls.for_size(size) if size in (4, 9, 16) else None
            if preset is None:
                raise BoardConfigError("symbols list is required for custom board sizes.")
            raw_symbols = preset.symbols

        if not isinstance(raw_symbols, Sequence) or isinstance(raw_symbols, (str, bytes)):
            raise BoardConfigError("symbols must be a list of strings.")

        if box_rows is None or box_columns is None:
            if size in (4, 9, 16):
                preset = cls.for_size(size)
                box_rows = preset.box_rows if box_rows is None else box_rows
                box_columns = preset.box_columns if box_columns is None else box_columns
            else:
                raise BoardConfigError("boxRows and boxColumns are required.")

        return cls(
            size=size,
            box_rows=box_rows,
            box_columns=box_columns,
            symbols=tuple(raw_symbols),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "size": self.size,
            "boxRows": self.box_rows,
            "boxColumns": self.box_columns,
            "symbols": list(self.symbols),
        }

    def is_valid_symbol(self, symbol: str | None) -> bool:
        return symbol is None or symbol in self.symbols

    def normalize_cell_value(self, raw: Any, *, compat: bool = True) -> str | None:
        """Normalize a raw cell value to canonical `str | None`.

        Strict mode (`compat=False`) allows only `None` or an exact member of `self.symbols`.
        Compatibility mode (`compat=True`) maps `0`, `"0"`, `"."`, `""`, and `None` to `None`,
        integers `1..9` to `"1".."9"`, and case-folds tokens matching `self.symbols` (e.g. `a–g` -> `A–G`).
        """
        if raw is None:
            return None

        if isinstance(raw, bool):
            raise BoardConfigError(f"Invalid symbol {raw!r}: booleans are not valid cell values.")

        if not compat:
            if not isinstance(raw, str) or raw not in self.symbols:
                raise BoardConfigError(
                    f"Invalid canonical symbol {raw!r} for {self.size}×{self.size} board."
                )
            return raw

        if isinstance(raw, int):
            if raw == 0:
                return None
            tok = str(raw)
            if tok in self.symbols:
                return tok
            raise BoardConfigError(
                f"Symbol {raw!r} is outside allowed symbols {list(self.symbols)}."
            )

        if isinstance(raw, str):
            tok = raw.strip()
            if tok in ("", "0", "."):
                return None
            if tok in self.symbols:
                return tok
            upper_tok = tok.upper()
            upper_map = {sym.upper(): sym for sym in self.symbols}
            if upper_tok in upper_map:
                return upper_map[upper_tok]
            raise BoardConfigError(
                f"Invalid symbol {raw!r} for {self.size}×{self.size} board "
                f"(allowed: {list(self.symbols)})."
            )

        raise BoardConfigError(f"Unsupported symbol type {type(raw).__name__}: {raw!r}.")
