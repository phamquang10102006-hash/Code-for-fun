"""BoardGenerator & Zero-Guess Logic Solvability Checker (Phase 4 — Creator & Generator).

Uses only deterministic, guess-free deduction (Basic Number Rule, Pairwise Subset Rule, and
Total Remaining Mine Count Rule) starting from `start_cell` to verify `LOGIC_SOLVABLE` maps
within explicit attempt and timeout caps. Full interactive Solver UI/API belongs to Phase 5.
"""

from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass
from enum import Enum
from typing import Any, Sequence

from .board_model import (
    BoardModel,
    BoardValidationError,
    FirstClickMode,
    validate_dimensions_and_mines,
)
from .solver import MinesweeperSolver, SolverConfig, SolverStatus


class GenerationMode(str, Enum):
    CLASSIC_RANDOM = "CLASSIC_RANDOM"
    LOGIC_SOLVABLE = "LOGIC_SOLVABLE"


@dataclass(frozen=True)
class GeneratorConfig:
    width: int
    height: int
    mine_count: int
    mode: GenerationMode = GenerationMode.CLASSIC_RANDOM
    first_click_mode: FirstClickMode = FirstClickMode.SAFE_ZERO_REGION
    seed: int | None = None
    start_cell: tuple[int, int] | None = None
    max_attempts: int = 120
    timeout_seconds: float = 3.0


def _reveal_safe_region(
    board: BoardModel,
    start_r: int,
    start_c: int,
    revealed: dict[tuple[int, int], int],
) -> None:
    """Open `(start_r, start_c)` via BFS Flood Fill assuming it has been proven safe."""
    queue: deque[tuple[int, int]] = deque([(start_r, start_c)])
    while queue:
        cr, cc = queue.popleft()
        if (cr, cc) in revealed or board.is_mine(cr, cc):
            continue
        adj = board.get_adjacent_mine_count(cr, cc)
        revealed[(cr, cc)] = adj
        if adj == 0:
            for nr, nc in board.get_neighbors(cr, cc):
                if (nr, nc) not in revealed:
                    queue.append((nr, nc))


def check_zero_guess_logic_solvable(
    board: BoardModel,
    start_cell: Sequence[int],
    *,
    max_iterations: int = 500,
    timeout_seconds: float = 2.0,
) -> dict[str, Any]:
    """Verify whether `board` is 100% solvable from `start_cell` with zero guessing.

    The deduction loop reads ONLY `revealed` cell numbers (never hidden `board.mines` until a
    cell has been proven safe and opened). Never reports `logicSolvable=True` if guessing is
    required or if iteration/time limits are exceeded.
    """
    if not board.mines_placed:
        raise BoardValidationError("Board must have placed mines before solvability check.")
    sr, sc = int(start_cell[0]), int(start_cell[1])
    board.require_in_bounds(sr, sc)

    if board.is_mine(sr, sc):
        return {
            "logicSolvable": False,
            "reason": "START_CELL_IS_MINE",
            "stepsCount": 0,
            "revealedRatio": 0.0,
            "techniquesUsed": [],
            "timedOut": False,
        }

    total_cells = board.width * board.height
    total_safe = total_cells - board.mine_count
    revealed: dict[tuple[int, int], int] = {}
    known_mines: set[tuple[int, int]] = set()
    techniques: list[str] = []

    def record_tech(name: str) -> None:
        if name not in techniques:
            techniques.append(name)

    # Initial reveal from authored startCell
    _reveal_safe_region(board, sr, sc, revealed)

    deadline = time.monotonic() + max(0.05, float(timeout_seconds))
    steps = 0

    while len(revealed) < total_safe:
        remaining_time = deadline - time.monotonic()
        if steps >= max_iterations or remaining_time <= 0:
            return {
                "logicSolvable": False,
                "reason": "SOLVER_LIMIT_REACHED",
                "stepsCount": steps,
                "revealedRatio": round(len(revealed) / max(1, total_safe), 4),
                "techniquesUsed": techniques,
                "timedOut": True,
            }

        # Reuse Phase 5 zero-guess Solver strictly on observable revealed clues (`trust_player_flags=False`)
        analysis = MinesweeperSolver.analyze(
            width=board.width,
            height=board.height,
            mine_count=board.mine_count,
            revealed_values=revealed,
            known_mines=known_mines,
            config=SolverConfig(
                trust_player_flags=False,
                max_states=15_000,
                timeout_seconds=min(0.75, max(0.05, remaining_time)),
            ),
        )
        for tech in analysis.get("techniquesUsed", []):
            record_tech(tech)

        status = analysis["status"]
        if status == SolverStatus.CONTRADICTION.value:
            return {
                "logicSolvable": False,
                "reason": "CONTRADICTION",
                "stepsCount": steps,
                "revealedRatio": round(len(revealed) / max(1, total_safe), 4),
                "techniquesUsed": techniques,
                "timedOut": False,
            }
        if status == SolverStatus.SEARCH_LIMIT_REACHED.value:
            return {
                "logicSolvable": False,
                "reason": "SOLVER_LIMIT_REACHED",
                "stepsCount": steps,
                "revealedRatio": round(len(revealed) / max(1, total_safe), 4),
                "techniquesUsed": techniques,
                "timedOut": True,
            }

        new_mines = [(int(r), int(c)) for r, c in analysis.get("mineCells", [])]
        new_safe = [(int(r), int(c)) for r, c in analysis.get("safeCells", [])]
        if new_mines:
            known_mines.update(new_mines)
        for pr, pc in new_safe:
            if (pr, pc) not in revealed:
                _reveal_safe_region(board, pr, pc, revealed)

        if not new_safe and not new_mines:
            if len(revealed) >= total_safe:
                break
            return {
                "logicSolvable": False,
                "reason": "LOGIC_STUCK",
                "stepsCount": steps,
                "revealedRatio": round(len(revealed) / max(1, total_safe), 4),
                "techniquesUsed": techniques,
                "timedOut": False,
            }

        steps += 1

    return {
        "logicSolvable": True,
        "reason": "SOLVED_NO_GUESS",
        "stepsCount": steps,
        "revealedRatio": 1.0,
        "techniquesUsed": techniques,
        "timedOut": False,
    }


class BoardGenerator:
    """Resource-bounded generator supporting `CLASSIC_RANDOM` and `LOGIC_SOLVABLE` boards."""

    @staticmethod
    def generate(config: GeneratorConfig) -> dict[str, Any]:
        validate_dimensions_and_mines(config.width, config.height, config.mine_count)

        max_attempts = max(1, min(int(config.max_attempts), 2000))
        timeout_seconds = max(0.1, min(float(config.timeout_seconds), 15.0))

        sr, sc = (
            config.start_cell
            if config.start_cell is not None
            else (config.height // 2, config.width // 2)
        )
        board_probe = BoardModel(config.width, config.height, 0)
        board_probe.require_in_bounds(sr, sc)

        t0 = time.monotonic()
        deadline = t0 + timeout_seconds

        if config.mode == GenerationMode.CLASSIC_RANDOM:
            board = BoardModel(config.width, config.height, config.mine_count)
            eff_mode = board.place_random_mines(
                safe_r=sr,
                safe_c=sc,
                first_click_mode=config.first_click_mode,
                seed=config.seed,
            )
            elapsed_ms = int((time.monotonic() - t0) * 1000)
            return {
                "status": "GENERATED",
                "mode": config.mode.value,
                "width": config.width,
                "height": config.height,
                "mineCount": config.mine_count,
                "seed": config.seed,
                "startCell": [sr, sc],
                "firstClickMode": config.first_click_mode.value,
                "effectiveFirstClickMode": eff_mode.value,
                "minePositions": sorted([[r, c] for r, c in board.mines]),
                "attemptsUsed": 1,
                "elapsedMs": elapsed_ms,
                "logicSolvable": None,
                "techniquesDetected": [],
                "message": "Đã sinh bản đồ CLASSIC_RANDOM.",
            }

        # LOGIC_SOLVABLE mode: enforce exact requested first_click_mode when SAFE_ZERO_REGION is chosen
        if config.first_click_mode == FirstClickMode.SAFE_ZERO_REGION:
            protected = {(sr, sc)} | set(board_probe.get_neighbors(sr, sc))
            if config.width * config.height - len(protected) < config.mine_count:
                elapsed_ms = int((time.monotonic() - t0) * 1000)
                return {
                    "status": "GENERATION_FAILED",
                    "mode": config.mode.value,
                    "reason": "INSUFFICIENT_SPACE_FOR_SAFE_ZERO_REGION",
                    "attemptsUsed": 0,
                    "elapsedMs": elapsed_ms,
                    "message": (
                        f"Không thể bảo đảm SAFE_ZERO_REGION quanh ({sr}, {sc}) "
                        f"với {config.mine_count} mìn trên bảng {config.width}×{config.height}."
                    ),
                }

        last_reason = "LOGIC_STUCK"
        attempts_used = 0
        for attempt in range(max_attempts):
            if time.monotonic() > deadline:
                elapsed_ms = int((time.monotonic() - t0) * 1000)
                return {
                    "status": "GENERATION_FAILED",
                    "mode": config.mode.value,
                    "reason": "TIMEOUT_REACHED",
                    "attemptsUsed": attempts_used,
                    "elapsedMs": elapsed_ms,
                    "message": (
                        f"Hết thời gian ({timeout_seconds:.1f}s) sau {attempts_used} lần thử; "
                        "không tìm thấy bản đồ LOGIC_SOLVABLE đạt chuẩn."
                    ),
                }

            attempts_used += 1
            candidate_seed = (config.seed + attempt) if config.seed is not None else None
            board = BoardModel(config.width, config.height, config.mine_count)
            eff_mode = board.place_random_mines(
                safe_r=sr,
                safe_c=sc,
                first_click_mode=config.first_click_mode,
                seed=candidate_seed,
            )
            remaining_time = max(0.05, deadline - time.monotonic())
            verdict = check_zero_guess_logic_solvable(
                board,
                (sr, sc),
                timeout_seconds=remaining_time,
            )
            last_reason = str(verdict["reason"])
            if verdict["logicSolvable"]:
                elapsed_ms = int((time.monotonic() - t0) * 1000)
                return {
                    "status": "GENERATED",
                    "mode": config.mode.value,
                    "width": config.width,
                    "height": config.height,
                    "mineCount": config.mine_count,
                    "seed": candidate_seed,
                    "startCell": [sr, sc],
                    "firstClickMode": config.first_click_mode.value,
                    "effectiveFirstClickMode": eff_mode.value,
                    "minePositions": sorted([[r, c] for r, c in board.mines]),
                    "attemptsUsed": attempts_used,
                    "elapsedMs": elapsed_ms,
                    "logicSolvable": True,
                    "stepsCount": verdict["stepsCount"],
                    "techniquesDetected": verdict["techniquesUsed"],
                    "message": f"Đã sinh bản đồ LOGIC_SOLVABLE sau {attempts_used} lần thử.",
                }

        elapsed_ms = int((time.monotonic() - t0) * 1000)
        return {
            "status": "GENERATION_FAILED",
            "mode": config.mode.value,
            "reason": f"MAX_ATTEMPTS_REACHED ({last_reason})",
            "attemptsUsed": attempts_used,
            "elapsedMs": elapsed_ms,
            "message": (
                f"Đã đạt giới hạn {max_attempts} lần thử mà chưa tạo được bản đồ "
                "LOGIC_SOLVABLE không cần đoán."
            ),
        }
