"""PuzzleSolver: Backtracking + DFS + Memoization + State Hashing + Pruning with resource limits."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from .board_manager import BoardManager
from .number_appender import NumberAppender
from .pair_finder import PairFinder, ValidPair
from .score_manager import ScoreManager, ScoringConfig


@dataclass
class SolverStep:
    """One recorded action inside a solved Number Match path."""

    step_index: int
    action: str  # "match_pair" | "add_numbers"
    board_after: list[list[int | None]]
    used_after: list[list[bool]]
    board_text_after: str
    score_delta: int
    cumulative_score: int
    adds_used_after: int
    remaining_after: int
    pos1: list[int] | None = None
    pos2: list[int] | None = None
    val1: int | None = None
    val2: int | None = None
    reason: str | None = None
    directions: list[str] = field(default_factory=list)
    rows_cleared: int = 0
    appended_sequence: list[int] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "step_index": self.step_index,
            "action": self.action,
            "pos1": self.pos1,
            "pos2": self.pos2,
            "val1": self.val1,
            "val2": self.val2,
            "reason": self.reason,
            "directions": list(self.directions),
            "rows_cleared": self.rows_cleared,
            "appended_sequence": list(self.appended_sequence),
            "board_after": self.board_after,
            "used_after": self.used_after,
            "board_text_after": self.board_text_after,
            "score_delta": self.score_delta,
            "cumulative_score": self.cumulative_score,
            "adds_used_after": self.adds_used_after,
            "remaining_after": self.remaining_after,
        }


@dataclass
class SolverResult:
    """Structured output returned by PuzzleSolver.solve()."""

    status: str  # "solved" | "unsolvable" | "limit_reached"
    solvable: bool | None  # True, False (proven), or None (limit reached before proof)
    optimal_guaranteed: bool
    limit_hit: str | None
    optimization_target: str
    states_explored: int
    pruned_states: int
    elapsed_ms: float
    total_steps: int
    adds_used: int
    final_score: int
    initial_board: list[list[int | None]]
    initial_board_text: str
    steps: list[dict[str, Any]]
    message: str
    append_order: str = "bottom_to_top"
    append_placement: str = "after_last_number"

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "solvable": self.solvable,
            "optimal_guaranteed": self.optimal_guaranteed,
            "limit_hit": self.limit_hit,
            "optimization_target": self.optimization_target,
            "append_order": self.append_order,
            "append_placement": self.append_placement,
            "states_explored": self.states_explored,
            "pruned_states": self.pruned_states,
            "elapsed_ms": round(self.elapsed_ms, 2),
            "total_steps": self.total_steps,
            "adds_used": self.adds_used,
            "final_score": self.final_score,
            "initial_board": self.initial_board,
            "initial_board_text": self.initial_board_text,
            "steps": self.steps,
            "message": self.message,
        }


class PuzzleSolver:
    """Searches for a winning sequence of pair matches and add-number actions."""

    VALID_TARGETS = ("fewest_adds", "fewest_moves", "highest_score", "first_found")

    @staticmethod
    def _is_bucket_parity_impossible(board: BoardManager) -> bool:
        """With 0 adds remaining, each {d, 10-d} bucket must have an even count to clear the board."""
        b0 = b1 = b2 = b3 = b4 = 0
        for row in board.to_grid():
            for val in row:
                if val is None:
                    continue
                if val in (1, 9):
                    b0 += 1
                elif val in (2, 8):
                    b1 += 1
                elif val in (3, 7):
                    b2 += 1
                elif val in (4, 6):
                    b3 += 1
                else:
                    b4 += 1
        return bool((b0 & 1) or (b1 & 1) or (b2 & 1) or (b3 & 1) or (b4 & 1))

    @staticmethod
    def _score_pair_ordering(board: BoardManager, pair: ValidPair) -> tuple[int, int, int]:
        """Heuristic order: row-clearing moves first, then non-wrap, then shortest gap."""
        grid = board.to_grid()
        rows_emitted = 0
        for r in {pair.pos1[0], pair.pos2[0]}:
            rem_in_r = sum(1 for v in grid[r] if v is not None)
            rem_by_pair = (1 if pair.pos1[0] == r else 0) + (1 if pair.pos2[0] == r else 0)
            if rem_in_r == rem_by_pair:
                rows_emitted += 1
        is_wrap_only = 1 if pair.directions == ("wrap_around",) else 0
        return (-rows_emitted, is_wrap_only, pair.gap_cells)

    @classmethod
    def solve(
        cls,
        board: BoardManager,
        max_adds: int = 5,
        scoring_config: ScoringConfig | None = None,
        optimization_target: str = "fewest_adds",
        max_states: int = 50_000,
        timeout_seconds: float = 5.0,
        append_order: str = "bottom_to_top",
        append_placement: str = "after_last_number",
    ) -> SolverResult:
        if optimization_target not in cls.VALID_TARGETS:
            raise ValueError(f"Unsupported optimization_target: {optimization_target}")
        NumberAppender.validate_rules(append_order, append_placement)
        if max_adds < 0:
            raise ValueError("max_adds cannot be negative.")
        if max_states < 1:
            raise ValueError("max_states must be >= 1.")
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be > 0.")

        score_manager = ScoreManager(scoring_config or ScoringConfig())
        start_time = time.perf_counter()
        deadline = start_time + timeout_seconds

        initial_clone = board.clone()
        initial_grid = initial_clone.to_grid()
        initial_text = initial_clone.to_text()

        # Trivial already-empty board
        if initial_clone.is_empty():
            return SolverResult(
                status="solved",
                solvable=True,
                optimal_guaranteed=True,
                limit_hit=None,
                optimization_target=optimization_target,
                states_explored=1,
                pruned_states=0,
                elapsed_ms=(time.perf_counter() - start_time) * 1000.0,
                total_steps=0,
                adds_used=0,
                final_score=0,
                initial_board=initial_grid,
                initial_board_text=initial_text,
                steps=[],
                message="Bảng đã trống sẵn, không cần thao tác nào.",
                append_order=append_order,
                append_placement=append_placement,
            )

        states_explored = 0
        pruned_states = 0
        limit_hit: str | None = None

        # Proven dead cache: canonical_board -> maximum remaining_adds proved unsolvable
        dead_max_rem_adds: dict[Any, int] = {}

        best_path: list[SolverStep] | None = None
        best_adds = max_adds + 1
        best_moves = 10**9
        best_score = -10**9

        def check_limits() -> bool:
            nonlocal limit_hit
            if limit_hit is not None:
                return True
            if states_explored >= max_states:
                limit_hit = "max_states"
                return True
            if time.perf_counter() >= deadline:
                limit_hit = "timeout"
                return True
            return False

        def is_better_solution(adds_used: int, moves: int, total_score: int) -> bool:
            if best_path is None:
                return True
            if optimization_target == "fewest_adds":
                return (adds_used, moves, -total_score) < (best_adds, best_moves, -best_score)
            if optimization_target == "fewest_moves":
                return (moves, adds_used, -total_score) < (best_moves, best_adds, -best_score)
            if optimization_target == "highest_score":
                return (total_score, -moves, -adds_used) > (best_score, -best_moves, -best_adds)
            return False

        # Per-search dominance caches for move/score optimization
        best_moves_seen: dict[tuple[Any, int], int] = {}
        best_score_seen: dict[tuple[Any, int], int] = {}

        def dfs(
            cur_board: BoardManager,
            adds_used: int,
            budget_adds: int,
            path: list[SolverStep],
            cum_score: int,
        ) -> bool:
            """Return True if a valid solution was found from this state."""
            nonlocal states_explored, pruned_states, best_path, best_adds, best_moves, best_score

            if check_limits():
                return False

            if cur_board.is_empty():
                moves_count = len(path)
                if is_better_solution(adds_used, moves_count, cum_score):
                    best_path = list(path)
                    best_adds = adds_used
                    best_moves = moves_count
                    best_score = cum_score
                return True

            rem_adds = budget_adds - adds_used
            rem_count = cur_board.remaining_count()

            # Prune by parity when no adds remain
            if rem_adds == 0 and cls._is_bucket_parity_impossible(cur_board):
                pruned_states += 1
                return False

            # Lower bound pruning on moves
            min_rem_moves = rem_count // 2 if (rem_count % 2 == 0) else (1 + rem_count)
            if optimization_target == "fewest_moves" and best_path is not None:
                if len(path) + min_rem_moves >= best_moves:
                    pruned_states += 1
                    return False

            if optimization_target == "fewest_adds" and best_path is not None:
                if adds_used > best_adds:
                    pruned_states += 1
                    return False
                if adds_used == best_adds and len(path) + min_rem_moves >= best_moves:
                    pruned_states += 1
                    return False

            key = cur_board.canonical_key()

            # Dead-state memoization: proven unsolvable with >= rem_adds
            proven_dead_rem = dead_max_rem_adds.get(key, -1)
            if rem_adds <= proven_dead_rem:
                pruned_states += 1
                return False

            # Dominance memoization
            state_key = (key, rem_adds)
            if optimization_target in ("fewest_moves", "fewest_adds"):
                prev_m = best_moves_seen.get(state_key)
                if prev_m is not None and len(path) >= prev_m:
                    pruned_states += 1
                    return False
                best_moves_seen[state_key] = len(path)
            elif optimization_target == "highest_score":
                prev_s = best_score_seen.get(state_key)
                if prev_s is not None and cum_score <= prev_s:
                    pruned_states += 1
                    return False
                best_score_seen[state_key] = cum_score
            elif optimization_target == "first_found":
                # In first_found, revisiting same (board, rem_adds) within the active search adds nothing
                if state_key in best_moves_seen:
                    pruned_states += 1
                    return False
                best_moves_seen[state_key] = len(path)

            states_explored += 1
            if check_limits():
                return False

            pairs = PairFinder.find_all_pairs(cur_board)
            pairs.sort(key=lambda p: cls._score_pair_ordering(cur_board, p))

            found_any = False

            for pair in pairs:
                next_board = cur_board.clone()
                rows_cleared = next_board.remove_pair(pair.pos1, pair.pos2)
                board_cleared = next_board.is_empty()
                score_info = score_manager.calculate_pair_score(
                    pair, rows_cleared=rows_cleared, board_cleared=board_cleared
                )
                delta = score_info["total_delta"]
                new_score = cum_score + delta

                step = SolverStep(
                    step_index=len(path) + 1,
                    action="match_pair",
                    pos1=[pair.pos1[0], pair.pos1[1]],
                    pos2=[pair.pos2[0], pair.pos2[1]],
                    val1=pair.val1,
                    val2=pair.val2,
                    reason=pair.reason,
                    directions=list(pair.directions),
                    rows_cleared=rows_cleared,
                    board_after=next_board.to_grid(),
                    used_after=next_board.to_used_grid(),
                    board_text_after=next_board.to_text(),
                    score_delta=delta,
                    cumulative_score=new_score,
                    adds_used_after=adds_used,
                    remaining_after=next_board.remaining_count(),
                )
                path.append(step)
                solved_child = dfs(next_board, adds_used, budget_adds, path, new_score)
                path.pop()

                if solved_child:
                    found_any = True
                    if optimization_target == "first_found":
                        return True
                if limit_hit is not None:
                    return found_any

            # Try Add Numbers branch if allowed by budget
            if rem_adds > 0 and rem_count > 0:
                next_board, seq, new_adds = NumberAppender.append_numbers(
                    cur_board,
                    adds_used,
                    budget_adds,
                    append_order=append_order,
                    append_placement=append_placement,
                )
                step = SolverStep(
                    step_index=len(path) + 1,
                    action="add_numbers",
                    appended_sequence=seq,
                    board_after=next_board.to_grid(),
                    used_after=next_board.to_used_grid(),
                    board_text_after=next_board.to_text(),
                    score_delta=0,
                    cumulative_score=cum_score,
                    adds_used_after=new_adds,
                    remaining_after=next_board.remaining_count(),
                )
                path.append(step)
                solved_child = dfs(next_board, new_adds, budget_adds, path, cum_score)
                path.pop()
                if solved_child:
                    found_any = True
                    if optimization_target == "first_found":
                        return True

            if limit_hit is None and not found_any:
                # Only record proven dead if we never hit limits and didn't prune better-cost duplicates
                if optimization_target == "first_found" or best_path is None:
                    dead_max_rem_adds[key] = max(dead_max_rem_adds.get(key, -1), rem_adds)

            return found_any

        if optimization_target == "fewest_adds":
            # Iterative deepening on add budget guarantees minimum-add solution cleanly
            for add_budget in range(0, max_adds + 1):
                best_moves_seen.clear()
                dfs(initial_clone, 0, add_budget, [], 0)
                if best_path is not None:
                    break
                if limit_hit is not None:
                    break
        else:
            dfs(initial_clone, 0, max_adds, [], 0)

        elapsed_ms = (time.perf_counter() - start_time) * 1000.0

        if best_path is not None:
            optimal = limit_hit is None
            note = (
                f"Tìm thấy lời giải tối ưu ({optimization_target}) sau {len(best_path)} bước, dùng {best_adds} lượt thêm số."
                if optimal
                else f"Tìm thấy lời giải ({len(best_path)} bước, {best_adds} lượt thêm số) trước khi chạm giới hạn {limit_hit}."
            )
            return SolverResult(
                status="solved",
                solvable=True,
                optimal_guaranteed=optimal,
                limit_hit=limit_hit,
                optimization_target=optimization_target,
                states_explored=states_explored,
                pruned_states=pruned_states,
                elapsed_ms=elapsed_ms,
                total_steps=len(best_path),
                adds_used=best_adds,
                final_score=best_score,
                initial_board=initial_grid,
                initial_board_text=initial_text,
                steps=[s.to_dict() for s in best_path],
                message=note,
                append_order=append_order,
                append_placement=append_placement,
            )

        if limit_hit is not None:
            reason_vi = (
                f"đạt giới hạn số trạng thái ({max_states})"
                if limit_hit == "max_states"
                else f"hết thời gian tìm kiếm ({timeout_seconds}s)"
            )
            return SolverResult(
                status="limit_reached",
                solvable=None,
                optimal_guaranteed=False,
                limit_hit=limit_hit,
                optimization_target=optimization_target,
                states_explored=states_explored,
                pruned_states=pruned_states,
                elapsed_ms=elapsed_ms,
                total_steps=0,
                adds_used=0,
                final_score=0,
                initial_board=initial_grid,
                initial_board_text=initial_text,
                steps=[],
                message=(
                    f"Chưa tìm thấy lời giải vì đã {reason_vi}. "
                    "Hệ thống không kết luận màn chơi vô nghiệm vì không gian tìm kiếm chưa được duyệt hết."
                ),
                append_order=append_order,
                append_placement=append_placement,
            )

        return SolverResult(
            status="unsolvable",
            solvable=False,
            optimal_guaranteed=True,
            limit_hit=None,
            optimization_target=optimization_target,
            states_explored=states_explored,
            pruned_states=pruned_states,
            elapsed_ms=elapsed_ms,
            total_steps=0,
            adds_used=0,
            final_score=0,
            initial_board=initial_grid,
            initial_board_text=initial_text,
            steps=[],
            message=(
                f"Đã chứng minh màn chơi KHÔNG có lời giải trong giới hạn {max_adds} lượt thêm số "
                f"(đã kiểm tra hết {states_explored} trạng thái)."
            ),
            append_order=append_order,
            append_placement=append_placement,
        )
