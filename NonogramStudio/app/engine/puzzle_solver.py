"""PuzzleSolver: Hybrid DP Line Solver + Constraint Propagation + Backtracking with resource limits."""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field
from typing import Any, Sequence

from .board_manager import BoardManager
from .cell_manager import CellState
from .clue_validator import ClueValidationError, ClueValidator
from .puzzle_validator import PuzzleValidationError, PuzzleValidator


@dataclass
class SolutionStep:
    """One recorded logical deduction or search guess step."""

    stepNumber: int
    technique: str  # "FULL_LINE" | "OVERLAP" | "CROSS_REFERENCE" | "BACKTRACKING_GUESS"
    affectedCells: list[list[int]]
    newStates: list[str]
    explanation: str
    sourceLine: dict[str, Any] | None
    isGuess: bool
    boardStateAfterStep: list[list[str]]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SolverResult:
    """Structured output classifying Nonogram solvability cleanly."""

    status: str  # INVALID_INPUT | NO_SOLUTION | UNIQUE_SOLUTION | MULTIPLE_SOLUTIONS | SEARCH_LIMIT_REACHED
    solutions_count: int
    solutions: list[list[list[int]]]
    states_explored: int
    elapsed_ms: float
    limit_hit: str | None
    steps: list[dict[str, Any]] = field(default_factory=list)
    certain_cells: dict[str, list[list[int]]] = field(default_factory=lambda: {"filled": [], "empty": []})
    message: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "solutions_count": self.solutions_count,
            "solutions": self.solutions,
            "states_explored": self.states_explored,
            "elapsed_ms": round(self.elapsed_ms, 2),
            "limit_hit": self.limit_hit,
            "steps": self.steps,
            "certain_cells": self.certain_cells,
            "message": self.message,
        }


class PuzzleSolver:
    """Nonogram solver using O(L*K) DP Line Solver + Constraint Propagation + MCF Backtracking."""

    VALID_STATUSES = (
        "INVALID_INPUT",
        "NO_SOLUTION",
        "UNIQUE_SOLUTION",
        "MULTIPLE_SOLUTIONS",
        "SEARCH_LIMIT_REACHED",
    )

    @staticmethod
    def dp_solve_line(
        line: Sequence[CellState],
        clue: Sequence[int],
        count_cap: int = 50_000,
    ) -> tuple[bool, list[CellState], int]:
        """
        Compute guaranteed cell states and completion count (capped) for a single line in O(L*K).
        Returns (is_satisfiable, deduced_line, approx_candidate_count).
        """
        L = len(line)
        K = len(clue)

        # Prefix sums of hard constraints
        filled_ps = [0] * (L + 1)
        empty_ps = [0] * (L + 1)
        for i, cell in enumerate(line):
            filled_ps[i + 1] = filled_ps[i] + (1 if cell == CellState.FILLED else 0)
            empty_ps[i + 1] = empty_ps[i] + (1 if cell == CellState.EMPTY else 0)

        if K == 0:
            if filled_ps[L] > 0:
                return False, list(line), 0
            return True, [CellState.EMPTY] * L, 1

        # dp_pref[j][pos]: number of valid ways to place first j groups cleanly inside [0..pos)
        dp_pref: list[list[int]] = [[0] * (L + 1) for _ in range(K + 1)]
        for pos in range(L + 1):
            dp_pref[0][pos] = 1 if filled_ps[pos] == 0 else 0

        # Precompute block_start_ok[j][s]: group j (0-indexed) can sit at [s, s+g) with valid left prefix
        block_start_ok: list[list[int]] = [[0] * L for _ in range(K)]
        for j in range(K):
            g = clue[j]
            for s in range(0, L - g + 1):
                e = s + g
                if empty_ps[e] != empty_ps[s]:
                    continue
                if j == 0:
                    ways_left = dp_pref[0][s]
                else:
                    if s == 0 or line[s - 1] == CellState.FILLED:
                        ways_left = 0
                    else:
                        ways_left = dp_pref[j][s - 1]
                if ways_left > 0:
                    block_start_ok[j][s] = ways_left
                    dp_pref[j + 1][e] = min(count_cap + 1, dp_pref[j + 1][e] + ways_left)

            # Propagate trailing non-FILLED positions rightward
            for pos in range(1, L + 1):
                if line[pos - 1] != CellState.FILLED:
                    dp_pref[j + 1][pos] = min(
                        count_cap + 1,
                        dp_pref[j + 1][pos] + dp_pref[j + 1][pos - 1],
                    )

        total_ways = dp_pref[K][L]
        if total_ways == 0:
            return False, list(line), 0

        # dp_suff[j][pos]: whether groups j..K-1 can cleanly fit inside [pos..L)
        dp_suff: list[list[bool]] = [[False] * (L + 1) for _ in range(K + 1)]
        for pos in range(L + 1):
            dp_suff[K][pos] = (filled_ps[L] - filled_ps[pos] == 0)

        fill_diff = [0] * (L + 1)
        for j in range(K - 1, -1, -1):
            g = clue[j]
            for s in range(0, L - g + 1):
                if block_start_ok[j][s] == 0:
                    continue
                e = s + g
                if j == K - 1:
                    right_ok = dp_suff[K][e]
                else:
                    right_ok = e < L and line[e] != CellState.FILLED and dp_suff[j + 1][e + 1]
                if right_ok:
                    dp_suff[j][s] = True
                    fill_diff[s] += 1
                    fill_diff[e] -= 1

            for pos in range(L - 1, -1, -1):
                if line[pos] != CellState.FILLED and dp_suff[j][pos + 1]:
                    dp_suff[j][pos] = True

        # Reconstruct forced FILLED / EMPTY for every position c
        deduced: list[CellState] = []
        active_fill_cover = 0
        for c in range(L):
            active_fill_cover += fill_diff[c]
            can_filled = line[c] != CellState.EMPTY and active_fill_cover > 0
            can_empty = False
            if line[c] != CellState.FILLED:
                for j in range(K + 1):
                    if dp_pref[j][c] > 0 and dp_suff[j][c + 1]:
                        can_empty = True
                        break

            if can_filled and can_empty:
                deduced.append(CellState.UNKNOWN)
            elif can_filled:
                deduced.append(CellState.FILLED)
            elif can_empty:
                deduced.append(CellState.EMPTY)
            else:
                return False, list(line), 0

        return True, deduced, min(total_ways, count_cap + 1)

    @staticmethod
    def generate_valid_patterns(
        length: int,
        clue: Sequence[int],
        max_patterns: int = 50_000,
    ) -> list[list[int]]:
        """Generate valid binary patterns for small/medium lines, capped by max_patterns."""
        if not clue:
            return [[0] * length]

        results: list[list[int]] = []
        k = len(clue)

        def backtrack(idx: int, pos: int, current: list[int]) -> None:
            if len(results) >= max_patterns:
                return
            if idx == k:
                results.append(current + [0] * (length - pos))
                return
            g = clue[idx]
            rem_min = sum(clue[idx + 1 :]) + max(0, k - idx - 1)
            max_start = length - g - rem_min
            for start in range(pos, max_start + 1):
                if len(results) >= max_patterns:
                    return
                prefix_zeros = [0] * (start - pos)
                ones = [1] * g
                sep = [0] if idx < k - 1 else []
                next_pos = start + g + (1 if idx < k - 1 else 0)
                backtrack(idx + 1, next_pos, current + prefix_zeros + ones + sep)

        backtrack(0, 0, [])
        return results

    @staticmethod
    def _classify_deduction_technique(
        line_len: int,
        clue: Sequence[int],
        was_cross_reference: bool,
    ) -> tuple[str, str]:
        if not clue:
            return "FULL_LINE", f"Gợi ý trống [] nên toàn bộ {line_len} ô bắt buộc trắng."
        if len(clue) == 1 and clue[0] == line_len:
            return "FULL_LINE", f"Gợi ý [{line_len}] bằng đúng độ dài {line_len}, toàn bộ tô đen."
        if sum(clue) + len(clue) - 1 == line_len:
            return "FULL_LINE", f"Gợi ý {list(clue)} lấp khít độ dài {line_len}, vị trí cố định hoàn toàn."
        if was_cross_reference:
            return "CROSS_REFERENCE", f"Kết hợp ràng buộc từ ô đã xác định và gợi ý {list(clue)}."
        return "OVERLAP", f"Giao thoa các cách đặt hợp lệ của gợi ý {list(clue)} trên độ dài {line_len}."

    @classmethod
    def propagate(
        cls,
        board: BoardManager,
        rows: Sequence[Sequence[int]],
        columns: Sequence[Sequence[int]],
        max_line_patterns: int = 50_000,
        record_steps: bool = False,
        steps_out: list[SolutionStep] | None = None,
    ) -> tuple[bool, dict[tuple[str, int], int]]:
        """
        Fixpoint constraint propagation using DP Line Solver across rows and columns.
        Returns (is_consistent, candidate_counts_by_line).
        """
        width = board.width
        height = board.height
        cand_counts: dict[tuple[str, int], int] = {}
        line_was_touched_externally: set[tuple[str, int]] = set()

        changed = True
        while changed:
            changed = False
            # Rows pass
            for r in range(height):
                row_vals = board.get_row(r)
                ok, deduced, ways = cls.dp_solve_line(row_vals, rows[r], count_cap=max_line_patterns)
                if not ok:
                    return False, cand_counts
                cand_counts[("row", r)] = ways

                affected: list[list[int]] = []
                new_states: list[str] = []
                for c in range(width):
                    if row_vals[c] == CellState.UNKNOWN and deduced[c] != CellState.UNKNOWN:
                        board.SetCellState(r, c, deduced[c])
                        affected.append([r, c])
                        new_states.append(deduced[c].value)
                        line_was_touched_externally.add(("col", c))
                        changed = True

                if affected and record_steps and steps_out is not None:
                    had_known = any(cell != CellState.UNKNOWN for cell in row_vals)
                    tech, reason = cls._classify_deduction_technique(
                        width, rows[r], was_cross_reference=("row", r) in line_was_touched_externally or had_known
                    )
                    steps_out.append(
                        SolutionStep(
                            stepNumber=len(steps_out) + 1,
                            technique=tech,
                            affectedCells=affected,
                            newStates=new_states,
                            explanation=f"Hàng {r + 1}: {reason}",
                            sourceLine={"axis": "row", "index": r},
                            isGuess=False,
                            boardStateAfterStep=board.to_state_grid(),
                        )
                    )

            # Columns pass
            for c in range(width):
                col_vals = board.get_column(c)
                ok, deduced, ways = cls.dp_solve_line(col_vals, columns[c], count_cap=max_line_patterns)
                if not ok:
                    return False, cand_counts
                cand_counts[("col", c)] = ways

                affected = []
                new_states = []
                for r in range(height):
                    if col_vals[r] == CellState.UNKNOWN and deduced[r] != CellState.UNKNOWN:
                        board.SetCellState(r, c, deduced[r])
                        affected.append([r, c])
                        new_states.append(deduced[r].value)
                        line_was_touched_externally.add(("row", r))
                        changed = True

                if affected and record_steps and steps_out is not None:
                    had_known = any(cell != CellState.UNKNOWN for cell in col_vals)
                    tech, reason = cls._classify_deduction_technique(
                        height, columns[c], was_cross_reference=("col", c) in line_was_touched_externally or had_known
                    )
                    steps_out.append(
                        SolutionStep(
                            stepNumber=len(steps_out) + 1,
                            technique=tech,
                            affectedCells=affected,
                            newStates=new_states,
                            explanation=f"Cột {c + 1}: {reason}",
                            sourceLine={"axis": "col", "index": c},
                            isGuess=False,
                            boardStateAfterStep=board.to_state_grid(),
                        )
                    )

        return True, cand_counts

    @classmethod
    def solve(
        cls,
        width: int,
        height: int,
        rows: Sequence[Sequence[int]],
        columns: Sequence[Sequence[int]],
        initial_board: BoardManager | None = None,
        max_states: int = 100_000,
        timeout_seconds: float = 10.0,
        max_solutions: int = 2,
        max_line_patterns: int = 50_000,
        record_steps: bool = True,
        compat_zero: bool = True,
    ) -> SolverResult:
        start_time = time.perf_counter()

        try:
            validated = ClueValidator.validate_clues(
                width=width,
                height=height,
                rows=rows,
                columns=columns,
                compat_zero=compat_zero,
            )
        except ClueValidationError as exc:
            return SolverResult(
                status="INVALID_INPUT",
                solutions_count=0,
                solutions=[],
                states_explored=0,
                elapsed_ms=(time.perf_counter() - start_time) * 1000.0,
                limit_hit=None,
                message=str(exc),
            )

        norm_rows = validated["rows"]
        norm_cols = validated["columns"]

        if initial_board is not None:
            if initial_board.width != width or initial_board.height != height:
                return SolverResult(
                    status="INVALID_INPUT",
                    solutions_count=0,
                    solutions=[],
                    states_explored=0,
                    elapsed_ms=(time.perf_counter() - start_time) * 1000.0,
                    limit_hit=None,
                    message="Initial board dimensions do not match clue dimensions.",
                )
            work_board = initial_board.clone()
        else:
            work_board = BoardManager(width=width, height=height)

        if max_states < 1 or timeout_seconds <= 0 or max_solutions < 1 or max_line_patterns < 1:
            return SolverResult(
                status="INVALID_INPUT",
                solutions_count=0,
                solutions=[],
                states_explored=0,
                elapsed_ms=(time.perf_counter() - start_time) * 1000.0,
                limit_hit=None,
                message="Resource limits must be strictly positive.",
            )

        deadline = start_time + timeout_seconds
        states_explored = 0
        limit_hit: str | None = None
        found_solutions: list[list[list[int]]] = []
        seen_solution_keys: set[tuple[tuple[int, ...], ...]] = set()
        visited_dead_states: set[tuple[tuple[str, ...], ...]] = set()
        winning_steps: list[SolutionStep] | None = None

        def board_key(b: BoardManager) -> tuple[tuple[str, ...], ...]:
            return tuple(tuple(cell.value for cell in b.get_row(r)) for r in range(height))

        def check_limits() -> bool:
            nonlocal limit_hit
            if limit_hit is not None:
                return True
            if len(found_solutions) >= max_solutions:
                return True
            if states_explored >= max_states:
                limit_hit = "max_states"
                return True
            if time.perf_counter() >= deadline:
                limit_hit = "timeout"
                return True
            return False

        def pick_mcf_unknown_cell(
            b: BoardManager,
            cand_counts: dict[tuple[str, int], int],
        ) -> tuple[int, int]:
            # Prefer unknown cell on most constrained line, breaking ties by known orthogonal neighbors.
            best_score = (10**9, 10**9, 0)
            best_cell = (0, 0)
            for r in range(height):
                rw = cand_counts.get(("row", r), 10**6)
                for c in range(width):
                    if b.get_cell_state(r, c) != CellState.UNKNOWN:
                        continue
                    cw = cand_counts.get(("col", c), 10**6)
                    known_neighbors = 0
                    for nr, nc in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
                        if 0 <= nr < height and 0 <= nc < width and b.get_cell_state(nr, nc) != CellState.UNKNOWN:
                            known_neighbors += 1
                    score = (min(rw, cw), rw + cw, -known_neighbors)
                    if score < best_score:
                        best_score = score
                        best_cell = (r, c)
            return best_cell

        def dfs(current_board: BoardManager, path_steps: list[SolutionStep]) -> bool:
            nonlocal states_explored, winning_steps
            if check_limits():
                return False

            b_key = board_key(current_board)
            if b_key in visited_dead_states:
                return False

            states_explored += 1
            if check_limits():
                return False

            branch_steps: list[SolutionStep] = list(path_steps) if record_steps else []
            ok, cand_counts = cls.propagate(
                current_board,
                norm_rows,
                norm_cols,
                max_line_patterns=max_line_patterns,
                record_steps=record_steps,
                steps_out=branch_steps if record_steps else None,
            )
            if not ok:
                visited_dead_states.add(b_key)
                return False

            if current_board.is_fully_determined():
                if PuzzleValidator.validate_board_against_clues(current_board, norm_rows, norm_cols):
                    bin_grid = current_board.to_binary_grid()
                    sol_key = tuple(tuple(row) for row in bin_grid)
                    if sol_key not in seen_solution_keys:
                        seen_solution_keys.add(sol_key)
                        found_solutions.append(bin_grid)
                        if winning_steps is None and record_steps:
                            winning_steps = branch_steps
                    return True
                visited_dead_states.add(b_key)
                return False

            # Branch on most constrained UNKNOWN cell (FILLED vs EMPTY)
            gr, gc = pick_mcf_unknown_cell(current_board, cand_counts)
            any_found = False
            for guess_state in (CellState.FILLED, CellState.EMPTY):
                if check_limits() or len(found_solutions) >= max_solutions:
                    break
                child = current_board.clone()
                child.SetCellState(gr, gc, guess_state)
                child_steps = list(branch_steps) if record_steps else []
                if record_steps:
                    child_steps.append(
                        SolutionStep(
                            stepNumber=len(child_steps) + 1,
                            technique="BACKTRACKING_GUESS",
                            affectedCells=[[gr, gc]],
                            newStates=[guess_state.value],
                            explanation=(
                                f"Chưa suy luận tất định được thêm nên giả thiết ô ({gr + 1}, {gc + 1}) là {guess_state.value}."
                            ),
                            sourceLine=None,
                            isGuess=True,
                            boardStateAfterStep=child.to_state_grid(),
                        )
                    )
                if dfs(child, child_steps):
                    any_found = True

            if not any_found and limit_hit is None:
                visited_dead_states.add(b_key)
            return any_found

        dfs(work_board, [])
        elapsed_ms = (time.perf_counter() - start_time) * 1000.0

        # Compute logical certainty cells across discovered solutions
        certain_filled: list[list[int]] = []
        certain_empty: list[list[int]] = []
        if found_solutions:
            for r in range(height):
                for c in range(width):
                    vals = {sol[r][c] for sol in found_solutions}
                    if vals == {1}:
                        certain_filled.append([r, c])
                    elif vals == {0}:
                        certain_empty.append([r, c])

        sol_count = len(found_solutions)
        if sol_count >= 2:
            return SolverResult(
                status="MULTIPLE_SOLUTIONS",
                solutions_count=sol_count,
                solutions=found_solutions,
                states_explored=states_explored,
                elapsed_ms=elapsed_ms,
                limit_hit=limit_hit,
                steps=[s.to_dict() for s in (winning_steps or [])],
                certain_cells={"filled": certain_filled, "empty": certain_empty},
                message=f"Phát hiện ít nhất {sol_count} lời giải hợp lệ (màn chơi không duy nhất nghiệm).",
            )

        if sol_count == 1:
            if limit_hit is not None:
                return SolverResult(
                    status="SEARCH_LIMIT_REACHED",
                    solutions_count=1,
                    solutions=found_solutions,
                    states_explored=states_explored,
                    elapsed_ms=elapsed_ms,
                    limit_hit=limit_hit,
                    steps=[s.to_dict() for s in (winning_steps or [])],
                    certain_cells={"filled": certain_filled, "empty": certain_empty},
                    message=(
                        f"Đã tìm thấy 1 lời giải nhưng chạm giới hạn {limit_hit} nên chưa chứng minh được tính duy nhất."
                    ),
                )
            return SolverResult(
                status="UNIQUE_SOLUTION",
                solutions_count=1,
                solutions=found_solutions,
                states_explored=states_explored,
                elapsed_ms=elapsed_ms,
                limit_hit=None,
                steps=[s.to_dict() for s in (winning_steps or [])],
                certain_cells={"filled": certain_filled, "empty": certain_empty},
                message=f"Tìm thấy lời giải DUY NHẤT sau {states_explored} trạng thái ({elapsed_ms:.2f} ms).",
            )

        if limit_hit is not None:
            return SolverResult(
                status="SEARCH_LIMIT_REACHED",
                solutions_count=0,
                solutions=[],
                states_explored=states_explored,
                elapsed_ms=elapsed_ms,
                limit_hit=limit_hit,
                message=(
                    f"Đã chạm giới hạn tài nguyên ({limit_hit}) sau {states_explored} trạng thái "
                    "nên không kết luận bài toán vô nghiệm."
                ),
            )

        return SolverResult(
            status="NO_SOLUTION",
            solutions_count=0,
            solutions=[],
            states_explored=states_explored,
            elapsed_ms=elapsed_ms,
            limit_hit=None,
            message=f"Đã chứng minh KHÔNG tồn tại lời giải hợp lệ sau {states_explored} trạng thái.",
        )

    @classmethod
    def solve_from_text(cls, text: str, **kwargs: Any) -> SolverResult:
        start_time = time.perf_counter()
        try:
            parsed = PuzzleValidator.parse_text_input(text)
        except PuzzleValidationError as exc:
            return SolverResult(
                status="INVALID_INPUT",
                solutions_count=0,
                solutions=[],
                states_explored=0,
                elapsed_ms=(time.perf_counter() - start_time) * 1000.0,
                limit_hit=None,
                message=str(exc),
            )
        return cls.solve(
            width=parsed["width"],
            height=parsed["height"],
            rows=parsed["rows"],
            columns=parsed["columns"],
            **kwargs,
        )

    @classmethod
    def solve_from_json(cls, payload: dict[str, Any] | str, compat_zero: bool = True, **kwargs: Any) -> SolverResult:
        start_time = time.perf_counter()
        try:
            parsed = PuzzleValidator.validate_json_input(payload, compat_zero=compat_zero)
        except PuzzleValidationError as exc:
            return SolverResult(
                status="INVALID_INPUT",
                solutions_count=0,
                solutions=[],
                states_explored=0,
                elapsed_ms=(time.perf_counter() - start_time) * 1000.0,
                limit_hit=None,
                message=str(exc),
            )
        return cls.solve(
            width=parsed["width"],
            height=parsed["height"],
            rows=parsed["rows"],
            columns=parsed["columns"],
            compat_zero=compat_zero,
            **kwargs,
        )
