"""GameEngine: core Minesweeper state machine, Flood Fill, First Click Safety, and Question Mark mode."""

from __future__ import annotations

from collections import deque
from typing import Any, Iterable, Sequence

from .board_model import (
    BoardModel,
    BoardValidationError,
    DifficultyPreset,
    FirstClickMode,
    GameStatus,
    InvalidMoveError,
    MarkState,
    resolve_board_config,
)


class MinesweeperEngine:
    """UI-independent Minesweeper gameplay engine enforcing all board and safety rules."""

    def __init__(
        self,
        *,
        difficulty: DifficultyPreset | str = DifficultyPreset.BEGINNER,
        width: int | None = None,
        height: int | None = None,
        mine_count: int | None = None,
        first_click_mode: FirstClickMode | str = FirstClickMode.SAFE_ZERO_REGION,
        allow_first_click_relocation: bool = False,
        question_mark_enabled: bool = False,
        seed: int | None = None,
        mine_positions: Iterable[Sequence[int]] | None = None,
        start_cell: Sequence[int] | None = None,
    ) -> None:
        cfg = resolve_board_config(
            difficulty=difficulty,
            width=width,
            height=height,
            mine_count=mine_count,
        )
        self.difficulty = cfg.difficulty
        self.first_click_mode = (
            first_click_mode
            if isinstance(first_click_mode, FirstClickMode)
            else FirstClickMode(str(first_click_mode).strip().upper())
        )
        self.allow_first_click_relocation = bool(allow_first_click_relocation)
        self.effective_first_click_mode: FirstClickMode = self.first_click_mode
        self.question_mark_enabled = bool(question_mark_enabled)
        self._seed = seed
        self._fixed_mine_positions: list[tuple[int, int]] | None = (
            [tuple(pos) for pos in mine_positions] if mine_positions is not None else None  # type: ignore[misc]
        )

        self._board = BoardModel(
            cfg.width,
            cfg.height,
            cfg.mine_count,
            mine_positions=self._fixed_mine_positions,
        )

        self.start_cell: tuple[int, int] | None = None
        if start_cell is not None:
            if not isinstance(start_cell, (tuple, list)) or len(start_cell) != 2:
                raise BoardValidationError("start_cell must be a [row, col] pair.")
            sr, sc = int(start_cell[0]), int(start_cell[1])
            self._board.require_in_bounds(sr, sc)
            if self._board.mines_placed and not self.allow_first_click_relocation and self._board.is_mine(sr, sc):
                raise BoardValidationError(
                    f"Fixed start_cell ({sr}, {sc}) cannot be placed on a mine."
                )
            self.start_cell = (sr, sc)

        self.revealed: set[tuple[int, int]] = set()
        self.flagged: set[tuple[int, int]] = set()
        self.questioned: set[tuple[int, int]] = set()
        self.exploded_cell: tuple[int, int] | None = None

        self.game_status: GameStatus = GameStatus.READY
        self.first_click_pending: bool = True
        self.first_click_pos: tuple[int, int] | None = None
        self.elapsed_seconds: int = 0
        self.reveal_actions: int = 0
        self.hints_used: int = 0
        self.hint_penalty_per_hint: int = 5
        self.hint_penalty: int = 0
        self.hint_history: list[dict[str, Any]] = []
        self._charged_hint_signatures: set[str] = set()
        self.score: int = 0
        self.auto_applied_actions: list[dict[str, Any]] = []

    @property
    def width(self) -> int:
        return self._board.width

    @property
    def height(self) -> int:
        return self._board.height

    @property
    def mine_count(self) -> int:
        return self._board.mine_count

    @property
    def remaining_mine_counter(self) -> int:
        """Mine counter equals `mineCount - flagCount`; Question marks do not affect it."""
        return self._board.mine_count - len(self.flagged)

    def get_revealed_number(self, r: int, c: int) -> int | None:
        """Return adjacent mine count (0..8) only if `(r, c)` is a revealed safe cell; else `None`."""
        self._board.require_in_bounds(r, c)
        if (r, c) not in self.revealed or self._board.is_mine(r, c):
            return None
        return self._board.adjacent_counts[r][c]

    def _ensure_active_board(self) -> None:
        if self.game_status in (GameStatus.WON, GameStatus.LOST):
            raise InvalidMoveError(
                f"Cannot modify board when game status is {self.game_status.value}."
            )
        if self.game_status == GameStatus.PAUSED:
            raise InvalidMoveError("Game is currently PAUSED; resume before interacting.")

    def set_question_mark_enabled(self, enabled: bool) -> None:
        self.question_mark_enabled = bool(enabled)

    def pause(self) -> GameStatus:
        if self.game_status == GameStatus.PLAYING:
            self.game_status = GameStatus.PAUSED
        return self.game_status

    def resume(self) -> GameStatus:
        if self.game_status == GameStatus.PAUSED:
            self.game_status = GameStatus.PLAYING
        return self.game_status

    def set_elapsed_seconds(self, seconds: int) -> None:
        if isinstance(seconds, bool) or not isinstance(seconds, int) or seconds < 0:
            raise BoardValidationError("elapsed_seconds must be an integer >= 0.")
        self.elapsed_seconds = seconds

    def restart(self, *, new_seed: int | None = None) -> dict[str, Any]:
        """Reset board state back to READY while preserving board dimensions/mode."""
        if new_seed is not None:
            self._seed = new_seed
        self._board = BoardModel(
            self._board.width,
            self._board.height,
            self._board.mine_count,
            mine_positions=self._fixed_mine_positions,
        )
        self.revealed.clear()
        self.flagged.clear()
        self.questioned.clear()
        self.exploded_cell = None
        self.game_status = GameStatus.READY
        self.first_click_pending = True
        self.first_click_pos = None
        self.elapsed_seconds = 0
        self.reveal_actions = 0
        self.hints_used = 0
        self.hint_penalty = 0
        self.hint_history.clear()
        self._charged_hint_signatures.clear()
        self.score = 0
        self.auto_applied_actions.clear()
        self.effective_first_click_mode = self.first_click_mode
        return self.get_state()

    def _prepare_first_click(self, r: int, c: int) -> None:
        """Guarantee first click safety, regenerating or deferring mines if needed."""
        self.first_click_pending = False
        self.first_click_pos = (r, c)
        self.game_status = GameStatus.PLAYING

        if not self._board.mines_placed:
            self.effective_first_click_mode = self._board.place_random_mines(
                safe_r=r,
                safe_c=c,
                first_click_mode=self.first_click_mode,
                seed=self._seed,
            )
            return

        # Fixed / published layout: preserve minePositions untouched unless Remix relocation is explicitly enabled.
        if not self.allow_first_click_relocation:
            self.effective_first_click_mode = self.first_click_mode
            return

        # Remix / Sandbox mode (`allow_first_click_relocation=True`):
        # relocate mines consistently with `self.first_click_mode`.
        protected = (
            {(r, c)} | set(self._board.get_neighbors(r, c))
            if self.first_click_mode == FirstClickMode.SAFE_ZERO_REGION
            else {(r, c)}
        )
        total = self._board.width * self._board.height
        if total - len(protected) < self._board.mine_count:
            protected = {(r, c)}
            self.effective_first_click_mode = FirstClickMode.SAFE_CELL
        else:
            self.effective_first_click_mode = self.first_click_mode

        conflicting = [pos for pos in self._board.mines if pos in protected]
        if conflicting:
            free_cells = [
                (nr, nc)
                for nr in range(self._board.height)
                for nc in range(self._board.width)
                if (nr, nc) not in protected and (nr, nc) not in self._board.mines
            ]
            next_mines = (self._board.mines - set(conflicting)) | set(free_cells[: len(conflicting)])
            self._board.set_mines(next_mines)

    def _flood_fill_from(self, start_r: int, start_c: int) -> list[tuple[int, int]]:
        """Iteratively expand 0-valued region and its safe perimeter without opening flagged cells."""
        newly_revealed: list[tuple[int, int]] = []
        queue: deque[tuple[int, int]] = deque([(start_r, start_c)])
        visited = set(self.revealed)

        while queue:
            cr, cc = queue.popleft()
            if (cr, cc) in visited or (cr, cc) in self.flagged or self._board.is_mine(cr, cc):
                continue
            visited.add((cr, cc))
            self.revealed.add((cr, cc))
            self.questioned.discard((cr, cc))
            newly_revealed.append((cr, cc))

            if self._board.get_adjacent_mine_count(cr, cc) == 0:
                for nr, nc in self._board.get_neighbors(cr, cc):
                    if (nr, nc) not in visited and (nr, nc) not in self.flagged:
                        queue.append((nr, nc))

        return newly_revealed

    def _check_win(self) -> bool:
        total_safe = self._board.width * self._board.height - self._board.mine_count
        if len(self.revealed) >= total_safe and self.game_status not in (GameStatus.LOST, GameStatus.WON):
            self.game_status = GameStatus.WON
            return True
        return False

    def reveal_cell(self, r: int, c: int) -> dict[str, Any]:
        """Open cell `(r, c)`, enforcing flag/revealed protections, first-click safety, and Flood Fill."""
        self._board.require_in_bounds(r, c)
        self._ensure_active_board()

        if (r, c) in self.revealed:
            raise InvalidMoveError(f"Cell ({r}, {c}) is already revealed.")
        if (r, c) in self.flagged:
            raise InvalidMoveError(f"Cannot reveal flagged cell ({r}, {c}); unflag it first.")

        if self.first_click_pending:
            self._prepare_first_click(r, c)

        self.reveal_actions += 1
        self.questioned.discard((r, c))

        if self._board.is_mine(r, c):
            self.revealed.add((r, c))
            self.exploded_cell = (r, c)
            self.game_status = GameStatus.LOST
            return self.get_state(newly_revealed=[(r, c)])

        newly_revealed = self._flood_fill_from(r, c)
        self._check_win()
        return self.get_state(newly_revealed=newly_revealed)

    def chord_cell(self, r: int, c: int) -> dict[str, Any]:
        """Reveal unmarked neighbors of an opened numbered cell when adjacent flags match its number."""
        self._board.require_in_bounds(r, c)
        self._ensure_active_board()

        if (r, c) not in self.revealed:
            raise InvalidMoveError(f"Cannot chord unrevealed cell ({r}, {c}).")
        adj = self._board.get_adjacent_mine_count(r, c)
        if adj <= 0:
            raise InvalidMoveError("Chording applies only to revealed cells with adjacent mine count > 0.")

        neighbors = self._board.get_neighbors(r, c)
        adj_flags = sum(1 for nr, nc in neighbors if (nr, nc) in self.flagged)
        if adj_flags != adj:
            raise InvalidMoveError(
                f"Flag count ({adj_flags}) around ({r}, {c}) does not match number ({adj})."
            )

        all_new: list[tuple[int, int]] = []
        for nr, nc in neighbors:
            if (nr, nc) in self.revealed or (nr, nc) in self.flagged:
                continue
            self.questioned.discard((nr, nc))
            if self._board.is_mine(nr, nc):
                self.revealed.add((nr, nc))
                self.exploded_cell = (nr, nc)
                self.game_status = GameStatus.LOST
                all_new.append((nr, nc))
                break
            all_new.extend(self._flood_fill_from(nr, nc))

        if self.game_status != GameStatus.LOST:
            self._check_win()
        return self.get_state(newly_revealed=all_new)

    def cycle_mark(self, r: int, c: int) -> dict[str, Any]:
        """Cycle unrevealed cell mark state:

        - Default (`question_mark_enabled=False`): UNMARKED <-> FLAGGED
        - Question Mark Mode (`question_mark_enabled=True`): UNMARKED -> FLAGGED -> QUESTION -> UNMARKED
        """
        self._board.require_in_bounds(r, c)
        self._ensure_active_board()

        if (r, c) in self.revealed:
            raise InvalidMoveError(f"Cannot flag or question an already revealed cell ({r}, {c}).")

        if self.game_status == GameStatus.READY:
            self.game_status = GameStatus.PLAYING

        if (r, c) in self.flagged:
            self.flagged.remove((r, c))
            if self.question_mark_enabled:
                self.questioned.add((r, c))
        elif (r, c) in self.questioned:
            self.questioned.remove((r, c))
        else:
            self.flagged.add((r, c))

        return self.get_state()

    def toggle_flag(self, r: int, c: int) -> dict[str, Any]:
        """Explicitly toggle Flag on/off on an unrevealed cell (clears `?` if present)."""
        self._board.require_in_bounds(r, c)
        self._ensure_active_board()

        if (r, c) in self.revealed:
            raise InvalidMoveError(f"Cannot flag an already revealed cell ({r}, {c}).")

        if self.game_status == GameStatus.READY:
            self.game_status = GameStatus.PLAYING

        self.questioned.discard((r, c))
        if (r, c) in self.flagged:
            self.flagged.remove((r, c))
        else:
            self.flagged.add((r, c))
        return self.get_state()

    def set_mark(self, r: int, c: int, mark: MarkState | str) -> dict[str, Any]:
        """Set an explicit MarkState (`UNMARKED`, `FLAGGED`, or `QUESTION` when enabled)."""
        self._board.require_in_bounds(r, c)
        self._ensure_active_board()

        if (r, c) in self.revealed:
            raise InvalidMoveError(f"Cannot mark an already revealed cell ({r}, {c}).")

        target = mark if isinstance(mark, MarkState) else MarkState(str(mark).strip().upper())
        if target == MarkState.QUESTION and not self.question_mark_enabled:
            raise InvalidMoveError("Question Mark Mode is disabled in Settings.")

        if self.game_status == GameStatus.READY and target != MarkState.UNMARKED:
            self.game_status = GameStatus.PLAYING

        self.flagged.discard((r, c))
        self.questioned.discard((r, c))
        if target == MarkState.FLAGGED:
            self.flagged.add((r, c))
        elif target == MarkState.QUESTION:
            self.questioned.add((r, c))

        return self.get_state()

    def record_hint_usage(
        self,
        *,
        hint_signature: str,
        hint_type: str,
        suggested_cell: list[int] | None,
        is_deduction: bool,
        is_probability: bool,
        charge_penalty: bool,
    ) -> dict[str, Any]:
        """Record a Hint delivery without mutating board cells or double-charging duplicates."""
        if not charge_penalty:
            return {
                "penaltyApplied": False,
                "penaltyAmount": 0,
                "duplicateHint": False,
                "hintsUsed": self.hints_used,
                "hintPenalty": self.hint_penalty,
            }

        if hint_signature in self._charged_hint_signatures:
            return {
                "penaltyApplied": False,
                "penaltyAmount": 0,
                "duplicateHint": True,
                "hintsUsed": self.hints_used,
                "hintPenalty": self.hint_penalty,
            }

        self._charged_hint_signatures.add(hint_signature)
        self.hints_used += 1
        self.hint_penalty += self.hint_penalty_per_hint
        entry = {
            "hintNumber": self.hints_used,
            "hintType": hint_type,
            "suggestedCell": suggested_cell,
            "isDeduction": is_deduction,
            "isProbability": is_probability,
            "penaltyApplied": True,
            "penaltyAmount": self.hint_penalty_per_hint,
            "revealedCount": len(self.revealed),
        }
        self.hint_history.append(entry)
        return {
            "penaltyApplied": True,
            "penaltyAmount": self.hint_penalty_per_hint,
            "duplicateHint": False,
            "hintsUsed": self.hints_used,
            "hintPenalty": self.hint_penalty,
        }

    def get_cell_mark(self, r: int, c: int) -> MarkState:
        self._board.require_in_bounds(r, c)
        if (r, c) in self.flagged:
            return MarkState.FLAGGED
        if (r, c) in self.questioned:
            return MarkState.QUESTION
        return MarkState.UNMARKED

    def get_state(
        self,
        *,
        newly_revealed: list[tuple[int, int]] | None = None,
    ) -> dict[str, Any]:
        """Build serialized GameState payload without exposing hidden mines or unrevealed numbers."""
        expose_mines = self.game_status in (GameStatus.WON, GameStatus.LOST)

        visible_numbers: list[list[int | None]] = [
            [
                self._board.adjacent_counts[r][c]
                if ((r, c) in self.revealed and not self._board.is_mine(r, c))
                else None
                for c in range(self._board.width)
            ]
            for r in range(self._board.height)
        ]

        wrong_flags = (
            sorted([[r, c] for r, c in self.flagged if (r, c) not in self._board.mines])
            if self.game_status == GameStatus.LOST
            else []
        )

        payload: dict[str, Any] = {
            "boardWidth": self._board.width,
            "boardHeight": self._board.height,
            "mineCount": self._board.mine_count,
            "revealedCells": sorted([[r, c] for r, c in self.revealed]),
            "flaggedCells": sorted([[r, c] for r, c in self.flagged]),
            "questionCells": sorted([[r, c] for r, c in self.questioned]),
            "questionMarkEnabled": self.question_mark_enabled,
            "adjacentMineCounts": visible_numbers,
            "gameStatus": self.game_status.value,
            "firstClick": self.first_click_pending,
            "firstClickPos": list(self.first_click_pos) if self.first_click_pos else None,
            "startCell": list(self.start_cell) if self.start_cell else None,
            "firstClickMode": self.first_click_mode.value,
            "effectiveFirstClickMode": self.effective_first_click_mode.value,
            "allowFirstClickRelocation": self.allow_first_click_relocation,
            "elapsedSeconds": self.elapsed_seconds,
            "remainingMineCounter": self.remaining_mine_counter,
            "revealActions": self.reveal_actions,
            "flagCount": len(self.flagged),
            "questionCount": len(self.questioned),
            "difficulty": self.difficulty.value,
            "score": self.score,
            "hintsUsed": self.hints_used,
            "hintPenalty": self.hint_penalty,
            "hintPenaltyPerHint": self.hint_penalty_per_hint,
            "hintHistory": list(self.hint_history),
            "autoAppliedActions": list(self.auto_applied_actions),
            "newlyRevealed": [[r, c] for r, c in (newly_revealed or [])],
            "explodedCell": list(self.exploded_cell) if self.exploded_cell else None,
            "wrongFlags": wrong_flags,
        }
        if expose_mines:
            payload["minePositions"] = sorted([[r, c] for r, c in self._board.mines])
        return payload

    def export_internal_recovery_snapshot(self) -> dict[str, Any]:
        """Backend-only snapshot for persisting active sessions across server restarts.

        Contains internal mine layout ONLY when already placed; never exposed directly to UI.
        """
        return {
            "schemaVersion": 1,
            "difficulty": self.difficulty.value,
            "width": self._board.width,
            "height": self._board.height,
            "mineCount": self._board.mine_count,
            "firstClickMode": self.first_click_mode.value,
            "effectiveFirstClickMode": self.effective_first_click_mode.value,
            "allowFirstClickRelocation": self.allow_first_click_relocation,
            "questionMarkEnabled": self.question_mark_enabled,
            "minesPlaced": self._board.mines_placed,
            "minePositions": sorted([[r, c] for r, c in self._board.mines]) if self._board.mines_placed else None,
            "startCell": list(self.start_cell) if self.start_cell else None,
            "firstClickPending": self.first_click_pending,
            "firstClickPos": list(self.first_click_pos) if self.first_click_pos else None,
            "revealedCells": sorted([[r, c] for r, c in self.revealed]),
            "flaggedCells": sorted([[r, c] for r, c in self.flagged]),
            "questionCells": sorted([[r, c] for r, c in self.questioned]),
            "explodedCell": list(self.exploded_cell) if self.exploded_cell else None,
            "gameStatus": self.game_status.value,
            "elapsedSeconds": self.elapsed_seconds,
            "revealActions": self.reveal_actions,
            "hintsUsed": self.hints_used,
            "hintPenalty": self.hint_penalty,
            "hintPenaltyPerHint": self.hint_penalty_per_hint,
            "hintHistory": list(self.hint_history),
            "chargedHintSignatures": sorted(self._charged_hint_signatures),
            "score": self.score,
            "autoAppliedActions": list(self.auto_applied_actions),
        }

    @classmethod
    def from_internal_recovery_snapshot(cls, data: dict[str, Any]) -> "MinesweeperEngine":
        """Rehydrate an active/paused engine cleanly from a validated backend recovery snapshot."""
        if not isinstance(data, dict):
            raise BoardValidationError("Recovery snapshot must be an object.")

        def _req_int(val: Any, name: str, *, minimum: int | None = None) -> int:
            if isinstance(val, bool) or not isinstance(val, int):
                raise BoardValidationError(f"Recovery snapshot field '{name}' must be an integer.")
            if minimum is not None and val < minimum:
                raise BoardValidationError(f"Recovery snapshot field '{name}' must be >= {minimum}.")
            return int(val)

        def _parse_pairs(raw: Any, name: str) -> list[tuple[int, int]]:
            if raw is None:
                return []
            if not isinstance(raw, list):
                raise BoardValidationError(f"Recovery snapshot field '{name}' must be a list of [row, col].")
            pairs: list[tuple[int, int]] = []
            for idx, item in enumerate(raw):
                if not isinstance(item, (list, tuple)) or len(item) != 2:
                    raise BoardValidationError(
                        f"Recovery snapshot field '{name}[{idx}]' must be [row, col]."
                    )
                r = _req_int(item[0], f"{name}[{idx}][0]")
                c = _req_int(item[1], f"{name}[{idx}][1]")
                pairs.append((r, c))
            return pairs

        schema_ver = _req_int(data.get("schemaVersion", 1), "schemaVersion")
        if schema_ver != 1:
            raise BoardValidationError(f"Unsupported recovery snapshot schemaVersion: {schema_ver}.")

        for req_key in ("width", "height", "mineCount"):
            if req_key not in data:
                raise BoardValidationError(f"Recovery snapshot missing integer '{req_key}'.")
        w = _req_int(data["width"], "width", minimum=1)
        h = _req_int(data["height"], "height", minimum=1)
        m = _req_int(data["mineCount"], "mineCount", minimum=0)

        mines_placed = data.get("minesPlaced", False)
        if not isinstance(mines_placed, bool):
            raise BoardValidationError("Recovery snapshot field 'minesPlaced' must be boolean.")

        raw_mines = data.get("minePositions")
        mine_positions: list[tuple[int, int]] | None = None
        if mines_placed:
            if raw_mines is None:
                raise BoardValidationError("Snapshot claims minesPlaced=True but minePositions is missing.")
            mine_positions = _parse_pairs(raw_mines, "minePositions")
        elif raw_mines is not None:
            mine_positions = None

        raw_start = data.get("startCell")
        start_cell: tuple[int, int] | None = None
        if raw_start is not None:
            parsed_start = _parse_pairs([raw_start], "startCell")
            start_cell = parsed_start[0]

        q_enabled = data.get("questionMarkEnabled", False)
        reloc_enabled = data.get("allowFirstClickRelocation", False)
        if not isinstance(q_enabled, bool) or not isinstance(reloc_enabled, bool):
            raise BoardValidationError("Snapshot boolean flags must have boolean type.")

        eng = cls(
            difficulty=str(data.get("difficulty", "custom")),
            width=w,
            height=h,
            mine_count=m,
            first_click_mode=str(data.get("firstClickMode", FirstClickMode.SAFE_ZERO_REGION.value)),
            allow_first_click_relocation=reloc_enabled,
            question_mark_enabled=q_enabled,
            seed=None,
            mine_positions=mine_positions,
            start_cell=start_cell,
        )

        eff_mode_raw = data.get("effectiveFirstClickMode")
        if eff_mode_raw:
            try:
                eng.effective_first_click_mode = FirstClickMode(str(eff_mode_raw).strip().upper())
            except ValueError as exc:
                raise BoardValidationError(f"Invalid effectiveFirstClickMode: {eff_mode_raw!r}") from exc

        fc_pending = data.get("firstClickPending", True)
        if not isinstance(fc_pending, bool):
            raise BoardValidationError("Recovery snapshot field 'firstClickPending' must be boolean.")
        eng.first_click_pending = fc_pending

        fc_pos = data.get("firstClickPos")
        if fc_pos is not None:
            parsed_fc = _parse_pairs([fc_pos], "firstClickPos")[0]
            eng._board.require_in_bounds(*parsed_fc)
            eng.first_click_pos = parsed_fc

        try:
            status = GameStatus(str(data.get("gameStatus", GameStatus.READY.value)).strip().upper())
        except ValueError as exc:
            raise BoardValidationError(f"Invalid gameStatus in snapshot: {data.get('gameStatus')!r}") from exc
        eng.game_status = status

        rev_pairs = _parse_pairs(data.get("revealedCells", []), "revealedCells")
        if status == GameStatus.READY and rev_pairs:
            raise BoardValidationError("Corrupt snapshot: READY state cannot have revealedCells.")
        if eng.first_click_pending and rev_pairs:
            raise BoardValidationError("Corrupt snapshot: firstClickPending=True cannot have revealedCells.")

        rev_set: set[tuple[int, int]] = set()
        for r, c in rev_pairs:
            eng._board.require_in_bounds(r, c)
            if eng._board.is_mine(r, c) and status != GameStatus.LOST:
                raise BoardValidationError(
                    f"Corrupt snapshot: revealed cell ({r}, {c}) is a mine in {status.value} state."
                )
            rev_set.add((r, c))

        flg_set: set[tuple[int, int]] = set()
        for r, c in _parse_pairs(data.get("flaggedCells", []), "flaggedCells"):
            eng._board.require_in_bounds(r, c)
            if (r, c) in rev_set:
                raise BoardValidationError(
                    f"Corrupt snapshot: cell ({r}, {c}) cannot be both revealed and flagged."
                )
            flg_set.add((r, c))

        q_set: set[tuple[int, int]] = set()
        for r, c in _parse_pairs(data.get("questionCells", []), "questionCells"):
            eng._board.require_in_bounds(r, c)
            if (r, c) in rev_set or (r, c) in flg_set:
                raise BoardValidationError(f"Corrupt snapshot: cell ({r}, {c}) overlaps revealed/flagged.")
            q_set.add((r, c))

        eng.revealed = rev_set
        eng.flagged = flg_set
        eng.questioned = q_set

        exp_cell = data.get("explodedCell")
        if exp_cell is not None:
            er, ec = _parse_pairs([exp_cell], "explodedCell")[0]
            eng._board.require_in_bounds(er, ec)
            eng.exploded_cell = (er, ec)

        elapsed_s = _req_int(data.get("elapsedSeconds", 0), "elapsedSeconds", minimum=0)
        if status == GameStatus.READY and elapsed_s != 0:
            raise BoardValidationError("Corrupt snapshot: READY state must have elapsedSeconds == 0.")
        eng.set_elapsed_seconds(elapsed_s)
        eng.reveal_actions = _req_int(data.get("revealActions", 0), "revealActions", minimum=0)
        eng.hints_used = _req_int(data.get("hintsUsed", 0), "hintsUsed", minimum=0)
        eng.hint_penalty_per_hint = _req_int(
            data.get("hintPenaltyPerHint", 5), "hintPenaltyPerHint", minimum=0
        )
        eng.hint_penalty = _req_int(
            data.get("hintPenalty", eng.hints_used * eng.hint_penalty_per_hint),
            "hintPenalty",
            minimum=0,
        )
        raw_hint_hist = data.get("hintHistory", [])
        raw_sigs = data.get("chargedHintSignatures", [])
        raw_auto = data.get("autoAppliedActions", [])
        if not isinstance(raw_hint_hist, list) or not isinstance(raw_sigs, list) or not isinstance(raw_auto, list):
            raise BoardValidationError("Snapshot hintHistory / chargedHintSignatures / autoAppliedActions must be lists.")
        eng.hint_history = list(raw_hint_hist)
        eng._charged_hint_signatures = set(str(s) for s in raw_sigs)
        eng.score = _req_int(data.get("score", 0), "score", minimum=0)
        eng.auto_applied_actions = list(raw_auto)
        return eng
