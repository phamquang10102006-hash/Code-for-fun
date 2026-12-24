"""BoardModel: size-agnostic Minesweeper board model, mine placement, and neighbor adjacency."""

from __future__ import annotations

import random
from dataclasses import dataclass
from enum import Enum
from typing import Iterable, Sequence


class BoardValidationError(ValueError):
    """Raised when board dimensions, mine counts, coordinates, or mine placements are invalid."""


class InvalidMoveError(ValueError):
    """Raised when an illegal gameplay move is attempted (e.g., flagging revealed cell, opening flagged cell)."""


class DifficultyPreset(str, Enum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    EXPERT = "expert"
    CUSTOM = "custom"


class FirstClickMode(str, Enum):
    SAFE_CELL = "SAFE_CELL"
    SAFE_ZERO_REGION = "SAFE_ZERO_REGION"


class GameStatus(str, Enum):
    READY = "READY"
    PLAYING = "PLAYING"
    WON = "WON"
    LOST = "LOST"
    PAUSED = "PAUSED"


class MarkState(str, Enum):
    UNMARKED = "UNMARKED"
    FLAGGED = "FLAGGED"
    QUESTION = "QUESTION"


@dataclass(frozen=True)
class DifficultyConfig:
    difficulty: DifficultyPreset
    width: int
    height: int
    mine_count: int


_PRESET_CONFIGS: dict[DifficultyPreset, DifficultyConfig] = {
    DifficultyPreset.BEGINNER: DifficultyConfig(DifficultyPreset.BEGINNER, width=9, height=9, mine_count=10),
    DifficultyPreset.INTERMEDIATE: DifficultyConfig(DifficultyPreset.INTERMEDIATE, width=16, height=16, mine_count=40),
    DifficultyPreset.EXPERT: DifficultyConfig(DifficultyPreset.EXPERT, width=30, height=16, mine_count=99),
}


def resolve_board_config(
    *,
    difficulty: DifficultyPreset | str = DifficultyPreset.BEGINNER,
    width: int | None = None,
    height: int | None = None,
    mine_count: int | None = None,
) -> DifficultyConfig:
    """Resolve and validate standard or custom board dimensions and mine count."""
    diff_enum = (
        difficulty
        if isinstance(difficulty, DifficultyPreset)
        else DifficultyPreset(str(difficulty).strip().lower())
    )
    if diff_enum != DifficultyPreset.CUSTOM:
        preset = _PRESET_CONFIGS[diff_enum]
        w = preset.width if width is None else width
        h = preset.height if height is None else height
        m = preset.mine_count if mine_count is None else mine_count
        if (w, h, m) != (preset.width, preset.height, preset.mine_count):
            diff_enum = DifficultyPreset.CUSTOM
    else:
        if width is None or height is None or mine_count is None:
            raise BoardValidationError(
                "Custom difficulty requires explicit width, height, and mine_count."
            )
        w, h, m = width, height, mine_count

    validate_dimensions_and_mines(w, h, m)
    return DifficultyConfig(difficulty=diff_enum, width=w, height=h, mine_count=m)


def validate_dimensions_and_mines(width: int, height: int, mine_count: int) -> None:
    """Validate that width, height, and mine_count form a playable Minesweeper grid."""
    if isinstance(width, bool) or not isinstance(width, int) or width < 1:
        raise BoardValidationError(f"Board width must be an integer >= 1 (got {width!r}).")
    if isinstance(height, bool) or not isinstance(height, int) or height < 1:
        raise BoardValidationError(f"Board height must be an integer >= 1 (got {height!r}).")
    if isinstance(mine_count, bool) or not isinstance(mine_count, int) or mine_count < 0:
        raise BoardValidationError(f"mine_count must be an integer >= 0 (got {mine_count!r}).")

    total = width * height
    if mine_count > total:
        raise BoardValidationError(
            f"mine_count ({mine_count}) exceeds total board cells ({total})."
        )
    # A playable Minesweeper board with mines must leave at least 1 safe cell for the first click.
    if total >= 1 and mine_count == total and mine_count > 0:
        raise BoardValidationError(
            f"mine_count ({mine_count}) cannot equal total board cells ({total}); "
            "at least 1 safe cell is required."
        )


class BoardModel:
    """Represents Minesweeper dimensions, mine layout, and 8-neighbor mine counts."""

    def __init__(
        self,
        width: int,
        height: int,
        mine_count: int,
        *,
        mine_positions: Iterable[Sequence[int]] | None = None,
    ) -> None:
        validate_dimensions_and_mines(width, height, mine_count)
        self.width = width
        self.height = height
        self.mine_count = mine_count
        self.mines: set[tuple[int, int]] = set()
        self.mines_placed: bool = False
        self.adjacent_counts: list[list[int]] = [[0 for _ in range(width)] for _ in range(height)]

        if mine_positions is not None:
            self.set_mines(mine_positions)

    def in_bounds(self, r: int, c: int) -> bool:
        return 0 <= r < self.height and 0 <= c < self.width

    def require_in_bounds(self, r: int, c: int) -> None:
        if not self.in_bounds(r, c):
            raise BoardValidationError(
                f"Coordinates ({r}, {c}) out of bounds for {self.width}×{self.height} board."
            )

    def get_neighbors(self, r: int, c: int) -> list[tuple[int, int]]:
        """Return up to 8 valid neighbor coordinates around `(r, c)`."""
        self.require_in_bounds(r, c)
        neighbors: list[tuple[int, int]] = []
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == 0 and dc == 0:
                    continue
                nr, nc = r + dr, c + dc
                if self.in_bounds(nr, nc):
                    neighbors.append((nr, nc))
        return neighbors

    def set_mines(self, positions: Iterable[Sequence[int]]) -> None:
        """Validate and install explicit mine coordinates without allowing duplicates."""
        parsed: list[tuple[int, int]] = []
        seen: set[tuple[int, int]] = set()
        for idx, pos in enumerate(positions):
            if not isinstance(pos, (tuple, list)) or len(pos) != 2:
                raise BoardValidationError(f"Mine position #{idx} must be a (r, c) pair.")
            r, c = pos[0], pos[1]
            if isinstance(r, bool) or isinstance(c, bool) or not isinstance(r, int) or not isinstance(c, int):
                raise BoardValidationError(f"Mine coordinates must be integers (got {pos!r}).")
            self.require_in_bounds(r, c)
            if (r, c) in seen:
                raise BoardValidationError(f"Duplicate mine position at ({r}, {c}).")
            seen.add((r, c))
            parsed.append((r, c))

        if len(parsed) != self.mine_count:
            raise BoardValidationError(
                f"Expected {self.mine_count} mines, got {len(parsed)}."
            )

        self.mines = set(parsed)
        self.mines_placed = True
        self._recompute_adjacency()

    def place_random_mines(
        self,
        *,
        safe_r: int,
        safe_c: int,
        first_click_mode: FirstClickMode = FirstClickMode.SAFE_ZERO_REGION,
        seed: int | None = None,
    ) -> FirstClickMode:
        """Place `mine_count` mines respecting first-click safety.

        Uses `SAFE_ZERO_REGION` when enough remaining cells exist outside the 3×3 first-click
        neighborhood; otherwise falls back cleanly to `SAFE_CELL`. Returns effective mode used.
        """
        self.require_in_bounds(safe_r, safe_c)
        all_cells = [(r, c) for r in range(self.height) for c in range(self.width)]
        total = len(all_cells)

        effective_mode = first_click_mode
        if first_click_mode == FirstClickMode.SAFE_ZERO_REGION:
            protected = {(safe_r, safe_c)} | set(self.get_neighbors(safe_r, safe_c))
            if total - len(protected) >= self.mine_count:
                candidates = [pos for pos in all_cells if pos not in protected]
            else:
                effective_mode = FirstClickMode.SAFE_CELL
                candidates = [pos for pos in all_cells if pos != (safe_r, safe_c)]
        else:
            candidates = [pos for pos in all_cells if pos != (safe_r, safe_c)]

        if len(candidates) < self.mine_count:
            raise BoardValidationError(
                f"Cannot place {self.mine_count} mines safely around ({safe_r}, {safe_c})."
            )

        rng = random.Random(seed)
        chosen = rng.sample(candidates, self.mine_count)
        self.set_mines(chosen)
        return effective_mode

    def _recompute_adjacency(self) -> None:
        self.adjacent_counts = [[0 for _ in range(self.width)] for _ in range(self.height)]
        for mr, mc in self.mines:
            self.adjacent_counts[mr][mc] = -1
        for r in range(self.height):
            for c in range(self.width):
                if (r, c) in self.mines:
                    continue
                self.adjacent_counts[r][c] = sum(
                    1 for nr, nc in self.get_neighbors(r, c) if (nr, nc) in self.mines
                )

    def is_mine(self, r: int, c: int) -> bool:
        self.require_in_bounds(r, c)
        return (r, c) in self.mines

    def get_adjacent_mine_count(self, r: int, c: int) -> int:
        self.require_in_bounds(r, c)
        return self.adjacent_counts[r][c]
