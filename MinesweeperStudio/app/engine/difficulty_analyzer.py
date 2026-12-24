"""Phase 8 — DifficultyAnalyzer separating Preset, Algorithmic, and Empirical Player Difficulty."""

from __future__ import annotations

from collections import deque
from typing import Any, Iterable, Sequence

from .board_model import BoardModel, DifficultyPreset
from .probability_analyzer import ProbabilityAnalyzer, ProbabilityConfig
from .solver import MinesweeperSolver, SolverConfig, SolverStatus


def _infer_preset_tier(width: int, height: int, mine_count: int) -> str:
    if (width, height, mine_count) == (9, 9, 10):
        return DifficultyPreset.BEGINNER.value
    if (width, height, mine_count) == (16, 16, 40):
        return DifficultyPreset.INTERMEDIATE.value
    if (width, height, mine_count) == (30, 16, 99):
        return DifficultyPreset.EXPERT.value
    return DifficultyPreset.CUSTOM.value


def _flood_reveal_safe(
    board: BoardModel,
    sr: int,
    sc: int,
    revealed: dict[tuple[int, int], int],
) -> None:
    q: deque[tuple[int, int]] = deque([(sr, sc)])
    while q:
        cr, cc = q.popleft()
        if (cr, cc) in revealed or board.is_mine(cr, cc):
            continue
        adj = board.get_adjacent_mine_count(cr, cc)
        revealed[(cr, cc)] = adj
        if adj == 0:
            for nr, nc in board.get_neighbors(cr, cc):
                if (nr, nc) not in revealed:
                    q.append((nr, nc))


class DifficultyAnalyzer:
    """Multi-dimensional Difficulty Analyzer: Preset vs Algorithmic vs Empirical Player stats."""

    @staticmethod
    def analyze_board(
        *,
        width: int,
        height: int,
        mine_count: int,
        mine_positions: Iterable[Sequence[int]] | None = None,
        start_cell: Sequence[int] | None = None,
        adjacent_mine_counts: Sequence[Sequence[int | None]] | None = None,
        empirical_stats: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Evaluate board difficulty without ever relying on mine density alone."""
        board_probe = BoardModel(width, height, mine_count, mine_positions=mine_positions)
        total_cells = width * height
        mine_density = round(mine_count / max(1, total_cells), 4)
        preset_tier = _infer_preset_tier(width, height, mine_count)

        techniques: list[str] = []
        steps_needed = 0
        max_comp_vars = 0
        component_count = 0
        uses_backtracking = False
        requires_guessing = False
        solvable_by_logic: bool | None = None

        # Case A: Static Level / Creator board analysis from authored start_cell
        if mine_positions is not None and start_cell is not None:
            sr, sc = int(start_cell[0]), int(start_cell[1])
            board_probe.require_in_bounds(sr, sc)
            if not board_probe.is_mine(sr, sc):
                revealed: dict[tuple[int, int], int] = {}
                known_mines: set[tuple[int, int]] = set()
                _flood_reveal_safe(board_probe, sr, sc, revealed)
                total_safe = total_cells - mine_count

                while len(revealed) < total_safe:
                    res = MinesweeperSolver.analyze(
                        width=width,
                        height=height,
                        mine_count=mine_count,
                        revealed_values=revealed,
                        known_mines=known_mines,
                        config=SolverConfig(trust_player_flags=False, max_states=15_000, timeout_seconds=0.8),
                    )
                    for t in res.get("techniquesUsed", []):
                        if t not in techniques:
                            techniques.append(t)
                    steps_needed += len(res.get("steps", []))

                    if res["status"] == SolverStatus.CONTRADICTION.value:
                        break
                    if res["status"] == SolverStatus.SEARCH_LIMIT_REACHED.value:
                        requires_guessing = True
                        uses_backtracking = True
                        break

                    new_m = [(int(r), int(c)) for r, c in res.get("mineCells", [])]
                    new_s = [(int(r), int(c)) for r, c in res.get("safeCells", [])]
                    if new_m:
                        known_mines.update(new_m)
                    for pr, pc in new_s:
                        if (pr, pc) not in revealed:
                            _flood_reveal_safe(board_probe, pr, pc, revealed)

                    if not new_s and not new_m:
                        # Measure residual component structure via ProbabilityAnalyzer
                        prob = ProbabilityAnalyzer.analyze(
                            width=width,
                            height=height,
                            mine_count=mine_count,
                            revealed_values=revealed,
                            config=ProbabilityConfig(max_states=10_000, timeout_seconds=0.5, allow_estimation=False),
                        )
                        cstats = prob.get("componentStatistics", [])
                        component_count = max(component_count, len(cstats))
                        if cstats:
                            max_comp_vars = max(
                                max_comp_vars,
                                max(int(c.get("variableCount", 0)) for c in cstats),
                            )
                        if len(revealed) < total_safe:
                            requires_guessing = True
                        break

                solvable_by_logic = len(revealed) >= total_safe
                uses_backtracking = "COMPONENT_BACKTRACKING" in techniques

        # Case B: Observable active board snapshot analysis (zero ground truth)
        elif adjacent_mine_counts is not None:
            prob = ProbabilityAnalyzer.analyze(
                width=width,
                height=height,
                mine_count=mine_count,
                adjacent_mine_counts=adjacent_mine_counts,
                config=ProbabilityConfig(max_states=15_000, timeout_seconds=0.8, allow_estimation=False),
            )
            techniques = list(prob.get("techniquesUsed", []))
            steps_needed = len(prob.get("steps", []))
            cstats = prob.get("componentStatistics", [])
            component_count = len(cstats)
            if cstats:
                max_comp_vars = max(int(c.get("variableCount", 0)) for c in cstats)
            uses_backtracking = "COMPONENT_BACKTRACKING" in techniques
            requires_guessing = prob.get("status") in (
                SolverStatus.LOGIC_STUCK.value,
                SolverStatus.PROBABILITY_AVAILABLE.value,
            )

        # Combine structural + algorithmic signals (not mine density alone!)
        score_index = 0.0
        score_index += mine_density * 100.0
        score_index += min(30.0, (total_cells / 480.0) * 25.0)
        score_index += min(25.0, steps_needed * 1.5)
        score_index += component_count * 4.0 + max_comp_vars * 1.2
        if "SUBSET_RULE" in techniques or "OVERLAPPING_CONSTRAINTS" in techniques:
            score_index += 15.0
        if "CONSTRAINT_PROPAGATION" in techniques:
            score_index += 10.0
        if uses_backtracking:
            score_index += 25.0
        if requires_guessing:
            score_index += 30.0

        if requires_guessing:
            algo_rating = "EXPERT_GUESS_REQUIRED"
        elif uses_backtracking or score_index >= 65.0:
            algo_rating = "HARD"
        elif (
            "SUBSET_RULE" in techniques
            or "OVERLAPPING_CONSTRAINTS" in techniques
            or "CONSTRAINT_PROPAGATION" in techniques
            or score_index >= 35.0
        ):
            algo_rating = "MEDIUM"
        else:
            algo_rating = "EASY"

        # Empirical difficulty classification from real player statistics if present
        emp_rating = "NO_DATA"
        emp_summary: dict[str, Any] = {"hasData": False, "rating": "NO_DATA"}
        if empirical_stats and int(empirical_stats.get("totalGames", 0)) > 0:
            wr = float(empirical_stats.get("winRate", 0.0))
            avg_hints = float(empirical_stats.get("averageHintsUsed", 0.0))
            if wr >= 0.75 and avg_hints < 0.5:
                emp_rating = "EASY"
            elif wr >= 0.45:
                emp_rating = "MEDIUM"
            else:
                emp_rating = "HARD"
            emp_summary = {
                "hasData": True,
                "rating": emp_rating,
                "totalGames": int(empirical_stats["totalGames"]),
                "winRate": wr,
                "averageCompletionTime": empirical_stats.get("averageCompletionTime"),
                "averageHintsUsed": avg_hints,
            }

        return {
            "width": width,
            "height": height,
            "totalCells": total_cells,
            "mineCount": mine_count,
            "mineDensity": mine_density,
            "presetDifficulty": preset_tier,
            "algorithmicDifficulty": algo_rating,
            "algorithmicScore": round(score_index, 2),
            "playerEmpiricalDifficulty": emp_summary,
            "solvableByPureLogic": solvable_by_logic,
            "requiresGuessing": requires_guessing,
            "usesComponentBacktracking": uses_backtracking,
            "stepsRequired": steps_needed,
            "componentCount": component_count,
            "maxComponentSize": max_comp_vars,
            "techniquesRequired": techniques,
        }
