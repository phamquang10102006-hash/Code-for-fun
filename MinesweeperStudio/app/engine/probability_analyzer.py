"""Phase 6 — Minesweeper Probability Analyzer (UI- and Ground-Truth-Independent).

Builds strictly on observable board clues and Phase 5 Solver constraint reductions.
Computes:
  1. Per-component valid mine distributions via bounded backtracking,
  2. Global mine budget combination via exact Dynamic Programming + binomial combinatorics
     over non-frontier unknown cells,
  3. Exact non-frontier cell probabilities from symmetry of unobserved cells,
  4. Honest probability classification: `EXACT`, `ESTIMATED`, or `UNAVAILABLE`.

NEVER accesses `BoardModel`, `MinesweeperEngine`, `_board`, or `minePositions`.
"""

from __future__ import annotations

import math
import random
import time
from collections import deque
from dataclasses import dataclass
from enum import Enum
from typing import Any, Iterable, Mapping, Sequence

from .solver import (
    MinesweeperSolver,
    SolverConfig,
    SolverStatus,
    _Constraint,
    _neighbors,
    _parse_and_validate_inputs,
    _sorted_coords,
)


class ProbabilityStatus(str, Enum):
    EXACT = "EXACT"
    ESTIMATED = "ESTIMATED"
    UNAVAILABLE = "UNAVAILABLE"


@dataclass(frozen=True)
class ProbabilityConfig:
    trust_player_flags: bool = False
    max_states: int = 25_000
    timeout_seconds: float = 1.5
    max_component_vars: int = 28
    allow_estimation: bool = True
    estimation_samples: int = 200
    estimation_seed: int | None = 0
    report_probability_available: bool = False


def _convolve_dists(
    dist_a: dict[int, int],
    dist_b: dict[int, int],
    max_sum: int,
) -> dict[int, int]:
    """Exact polynomial/histogram convolution truncated above `max_sum`."""
    out: dict[int, int] = {}
    for sa, wa in dist_a.items():
        if wa <= 0:
            continue
        for sb, wb in dist_b.items():
            s = sa + sb
            if s <= max_sum and wb > 0:
                out[s] = out.get(s, 0) + wa * wb
    return out


class ProbabilityAnalyzer:
    """Exact combinatorial + bounded estimation probability analyzer for Minesweeper."""

    ESTIMATION_WARNING = (
        "Cảnh báo: Không gian trạng thái vượt giới hạn duyệt toàn bộ; các giá trị dưới đây là "
        "ƯỚC LƯỢNG (ESTIMATED, isExact=false) và không phải xác suất chính xác hay kết luận chắc chắn."
    )

    @classmethod
    def analyze(
        cls,
        *,
        width: int,
        height: int,
        mine_count: int,
        adjacent_mine_counts: Sequence[Sequence[int | None]] | None = None,
        revealed_cells: Iterable[Sequence[int]] | None = None,
        revealed_values: Mapping[tuple[int, int], int] | None = None,
        flagged_cells: Iterable[Sequence[int]] | None = None,
        config: ProbabilityConfig | None = None,
    ) -> dict[str, Any]:
        """Run Solver deduction + combinatorial Probability Analysis on observable state only."""
        cfg = config or ProbabilityConfig()
        t0 = time.monotonic()
        deadline = t0 + max(0.0001, float(cfg.timeout_seconds))

        revealed, player_flags, err = _parse_and_validate_inputs(
            width=width,
            height=height,
            mine_count=mine_count,
            adjacent_mine_counts=adjacent_mine_counts,
            revealed_cells=revealed_cells,
            revealed_values=revealed_values,
            flagged_cells=flagged_cells,
        )
        if err is not None or revealed is None:
            solver_err = MinesweeperSolver.analyze(
                width=width,
                height=height,
                mine_count=mine_count,
                adjacent_mine_counts=adjacent_mine_counts,
                revealed_cells=revealed_cells,
                revealed_values=revealed_values,
                flagged_cells=flagged_cells,
                config=SolverConfig(
                    trust_player_flags=cfg.trust_player_flags,
                    max_states=cfg.max_states,
                    timeout_seconds=cfg.timeout_seconds,
                    max_component_vars=cfg.max_component_vars,
                ),
            )
            return {
                **solver_err,
                "probabilityStatus": ProbabilityStatus.UNAVAILABLE.value,
                "cellProbabilities": {},
                "exactProbabilities": {},
                "estimatedProbabilities": {},
                "lowestRiskCells": [],
                "nonFrontierProbability": None,
                "totalSolutions": None,
                "componentStatistics": [],
            }

        # Step 1: Run Phase 5 Solver to extract all guaranteed deductions & check contradictions
        solver_res = MinesweeperSolver.analyze(
            width=width,
            height=height,
            mine_count=mine_count,
            revealed_values=revealed,
            flagged_cells=player_flags if flagged_cells is not None else None,
            config=SolverConfig(
                trust_player_flags=cfg.trust_player_flags,
                max_states=cfg.max_states,
                timeout_seconds=max(0.001, (deadline - time.monotonic()) * 0.75),
                max_component_vars=cfg.max_component_vars,
                report_probability_available=cfg.report_probability_available,
            ),
        )

        solver_states = int(solver_res.get("statesExplored", 0))
        states_explored = solver_states
        warnings = list(solver_res.get("warnings", []))

        if solver_res["status"] == SolverStatus.CONTRADICTION.value:
            return {
                **solver_res,
                "probabilityStatus": ProbabilityStatus.UNAVAILABLE.value,
                "cellProbabilities": {},
                "exactProbabilities": {},
                "estimatedProbabilities": {},
                "lowestRiskCells": [],
                "nonFrontierProbability": None,
                "totalSolutions": 0,
                "componentStatistics": [],
                "elapsedMs": int((time.monotonic() - t0) * 1000),
            }

        # Identify logically deduced cells vs remaining uncertain unknown cells
        deduced_safe: set[tuple[int, int]] = {
            (int(r), int(c)) for r, c in solver_res.get("safeCells", [])
        }
        deduced_mines: set[tuple[int, int]] = {
            (int(r), int(c)) for r, c in solver_res.get("mineCells", [])
        }
        assumed_flags: set[tuple[int, int]] = {
            (int(r), int(c)) for r, c in solver_res.get("assumedFlagMines", [])
        }
        all_known_mines = deduced_mines | assumed_flags

        all_cells = {(r, c) for r in range(height) for c in range(width)}
        uncertain_cells = sorted(
            all_cells - set(revealed.keys()) - deduced_safe - all_known_mines
        )
        remaining_mines = mine_count - len(all_known_mines)

        def build_deduced_entries() -> dict[str, dict[str, Any]]:
            entries: dict[str, dict[str, Any]] = {}
            for r, c in sorted(deduced_safe):
                entries[f"{r},{c}"] = {
                    "row": r,
                    "col": c,
                    "mineProbability": 0.0,
                    "safeProbability": 1.0,
                    "confidence": 1.0,
                    "calculationMethod": "LOGIC_DEDUCTION",
                    "isExact": True,
                    "isDeduction": True,
                    "classification": "DEDUCED_SAFE",
                    "reason": "Solver đã chứng minh ô này chắc chắn an toàn bằng suy luận logic.",
                }
            for r, c in sorted(deduced_mines):
                entries[f"{r},{c}"] = {
                    "row": r,
                    "col": c,
                    "mineProbability": 1.0,
                    "safeProbability": 0.0,
                    "confidence": 1.0,
                    "calculationMethod": "LOGIC_DEDUCTION",
                    "isExact": True,
                    "isDeduction": True,
                    "classification": "DEDUCED_MINE",
                    "reason": "Solver đã chứng minh ô này chắc chắn là mìn bằng suy luận logic.",
                }
            if cfg.trust_player_flags:
                for r, c in sorted(assumed_flags):
                    entries[f"{r},{c}"] = {
                        "row": r,
                        "col": c,
                        "mineProbability": 1.0,
                        "safeProbability": 0.0,
                        "confidence": 1.0,
                        "calculationMethod": "ASSUMED_PLAYER_FLAG",
                        "isExact": True,
                        "isDeduction": False,
                        "classification": "ASSUMED_PLAYER_FLAG",
                        "reason": "Giả định ô là mìn theo cờ do người chơi đặt (trustPlayerFlags=true).",
                    }
            return entries

        base_entries = build_deduced_entries()

        # Trivial case: 0 remaining uncertain cells -> solved / exact
        if not uncertain_cells:
            if remaining_mines != 0:
                return cls._contradiction_result(
                    solver_res,
                    warnings,
                    "Không còn ô chưa xác định nhưng số mìn còn lại khác 0.",
                    states_explored,
                    t0,
                )
            exact_entries = {k: v for k, v in base_entries.items() if v["isExact"]}
            return {
                **solver_res,
                "probabilityStatus": ProbabilityStatus.EXACT.value,
                "cellProbabilities": base_entries,
                "exactProbabilities": exact_entries,
                "estimatedProbabilities": {},
                "lowestRiskCells": [],
                "nonFrontierProbability": {
                    "cellCount": 0,
                    "mineProbability": None,
                    "safeProbability": None,
                    "expectedMines": 0.0,
                    "isExact": True,
                },
                "totalSolutions": 1,
                "componentStatistics": [],
                "statesExplored": states_explored,
                "warnings": warnings,
                "elapsedMs": int((time.monotonic() - t0) * 1000),
            }

        # Build residual reduced constraints on `uncertain_cells`
        constraints: list[_Constraint] = []
        uncertain_set = set(uncertain_cells)
        for (r, c), num in sorted(revealed.items()):
            adj_known = 0
            vars_here: set[tuple[int, int]] = set()
            for pos in _neighbors(r, c, width, height):
                if pos in all_known_mines:
                    adj_known += 1
                elif pos in uncertain_set:
                    vars_here.add(pos)
            needed = num - adj_known
            if needed < 0 or needed > len(vars_here):
                return cls._contradiction_result(
                    solver_res,
                    warnings,
                    f"Mâu thuẫn ràng buộc còn lại tại ({r}, {c}).",
                    states_explored,
                    t0,
                )
            if vars_here:
                constraints.append(
                    _Constraint(
                        source=(r, c),
                        original_number=num,
                        variables=frozenset(vars_here),
                        needed_mines=needed,
                    )
                )

        # Deduplicate constraints on identical variable sets
        eq_by_vars: dict[frozenset[tuple[int, int]], _Constraint] = {}
        for eq in constraints:
            prev = eq_by_vars.get(eq.variables)
            if prev is not None and prev.needed_mines != eq.needed_mines:
                return cls._contradiction_result(
                    solver_res,
                    warnings,
                    f"Mâu thuẫn giữa hai ràng buộc trên cùng nhóm ô quanh ({eq.source[0]}, {eq.source[1]}).",
                    states_explored,
                    t0,
                )
            eq_by_vars[eq.variables] = eq
        unique_eqs = list(eq_by_vars.values())

        # Decompose frontier into connected components
        var_to_eqs: dict[tuple[int, int], list[int]] = {}
        for idx, eq in enumerate(unique_eqs):
            for v in eq.variables:
                var_to_eqs.setdefault(v, []).append(idx)

        visited_vars: set[tuple[int, int]] = set()
        components: list[tuple[list[tuple[int, int]], list[_Constraint]]] = []
        for v in sorted(var_to_eqs.keys()):
            if v in visited_vars:
                continue
            comp_vars: set[tuple[int, int]] = set()
            comp_eq_idxs: set[int] = set()
            q: deque[tuple[int, int]] = deque([v])
            visited_vars.add(v)
            while q:
                cur = q.popleft()
                comp_vars.add(cur)
                for eq_i in var_to_eqs[cur]:
                    if eq_i not in comp_eq_idxs:
                        comp_eq_idxs.add(eq_i)
                        for nxt in unique_eqs[eq_i].variables:
                            if nxt not in visited_vars:
                                visited_vars.add(nxt)
                                q.append(nxt)
            components.append((sorted(comp_vars), [unique_eqs[i] for i in sorted(comp_eq_idxs)]))

        non_frontier = [pos for pos in uncertain_cells if pos not in visited_vars]
        f_count = len(non_frontier)

        # Case A: Zero frontier constraints -> pure non-frontier combinatorics
        if not components:
            if remaining_mines < 0 or remaining_mines > f_count:
                return cls._contradiction_result(
                    solver_res,
                    warnings,
                    f"Số mìn còn lại ({remaining_mines}) không khớp {f_count} ô chưa mở.",
                    states_explored,
                    t0,
                )
            total_sols = math.comb(f_count, remaining_mines)
            p_mine = remaining_mines / f_count if f_count > 0 else 0.0
            p_safe = 1.0 - p_mine
            conf = max(p_mine, p_safe)
            out_entries = dict(base_entries)
            for r, c in non_frontier:
                out_entries[f"{r},{c}"] = {
                    "row": r,
                    "col": c,
                    "mineProbability": round(p_mine, 6),
                    "safeProbability": round(p_safe, 6),
                    "confidence": round(conf, 6),
                    "calculationMethod": "EXACT_NON_FRONTIER_COMBINATORICS",
                    "isExact": True,
                    "isDeduction": False,
                    "classification": "UNCERTAIN_NON_FRONTIER",
                    "reason": (
                        f"Đối xứng trên {f_count} ô ngoài frontier với {remaining_mines} mìn còn lại "
                        f"({remaining_mines}/{f_count})."
                    ),
                }
            uncertain_coords = [[r, c] for r, c in non_frontier]
            return {
                **solver_res,
                "probabilityStatus": ProbabilityStatus.EXACT.value,
                "cellProbabilities": out_entries,
                "exactProbabilities": out_entries,
                "estimatedProbabilities": {},
                "lowestRiskCells": uncertain_coords,
                "nonFrontierProbability": {
                    "cellCount": f_count,
                    "mineProbability": round(p_mine, 6),
                    "safeProbability": round(p_safe, 6),
                    "expectedMines": float(remaining_mines),
                    "isExact": True,
                },
                "totalSolutions": total_sols,
                "componentStatistics": [],
                "statesExplored": states_explored,
                "warnings": warnings,
                "elapsedMs": int((time.monotonic() - t0) * 1000),
            }

        # Case B: Enumerate valid configurations per connected component within budget
        comp_results: list[dict[str, Any]] = []
        any_incomplete = False
        limit_reasons: list[str] = []
        budget_exhausted = (solver_states >= cfg.max_states) or (time.monotonic() >= deadline)
        dp_states = 0

        for comp_idx, (comp_vars, comp_eqs) in enumerate(components):
            n_vars = len(comp_vars)
            if budget_exhausted or time.monotonic() >= deadline:
                budget_exhausted = True
                any_incomplete = True
                limit_reasons.append(
                    f"Đạt giới hạn tìm kiếm (max_states={cfg.max_states} hoặc timeout={cfg.timeout_seconds}s) trước khi hoàn tất phân tích."
                )
                comp_results.append(
                    {
                        "componentIndex": comp_idx,
                        "vars": comp_vars,
                        "eqs": comp_eqs,
                        "complete": False,
                        "countsByK": {},
                        "hitsByK": {},
                    }
                )
                continue
            if n_vars > cfg.max_component_vars:
                any_incomplete = True
                limit_reasons.append(
                    f"Component #{comp_idx} có {n_vars} biến > max_component_vars={cfg.max_component_vars}."
                )
                comp_results.append(
                    {
                        "componentIndex": comp_idx,
                        "vars": comp_vars,
                        "eqs": comp_eqs,
                        "complete": False,
                        "countsByK": {},
                        "hitsByK": {},
                    }
                )
                continue

            var_index = {pos: i for i, pos in enumerate(comp_vars)}
            order = sorted(
                range(n_vars),
                key=lambda idx: (-len(var_to_eqs[comp_vars[idx]]), comp_vars[idx]),
            )
            eq_specs = [([var_index[p] for p in eq.variables], eq.needed_mines) for eq in comp_eqs]
            var_touching_eqs: list[list[int]] = [[] for _ in range(n_vars)]
            for eq_i, (idxs, _) in enumerate(eq_specs):
                for vi in idxs:
                    var_touching_eqs[vi].append(eq_i)

            assignment = [-1] * n_vars
            eq_assigned = [0] * len(eq_specs)
            eq_unassigned = [len(idxs) for idxs, _ in eq_specs]
            counts_by_k: dict[int, int] = {}
            hits_by_k: dict[int, list[int]] = {}
            aborted = False

            def bt(step_i: int, mines_so_far: int) -> None:
                nonlocal dp_states, aborted
                if aborted:
                    return
                if dp_states >= cfg.max_states or time.monotonic() >= deadline:
                    aborted = True
                    return
                dp_states += 1
                if mines_so_far > remaining_mines:
                    return
                if step_i == n_vars:
                    counts_by_k[mines_so_far] = counts_by_k.get(mines_so_far, 0) + 1
                    vec = hits_by_k.get(mines_so_far)
                    if vec is None:
                        vec = [0] * n_vars
                        hits_by_k[mines_so_far] = vec
                    for vi, val in enumerate(assignment):
                        if val == 1:
                            vec[vi] += 1
                    return
                vi = order[step_i]
                touching = var_touching_eqs[vi]
                for choice in (0, 1):
                    feasible = True
                    assignment[vi] = choice
                    for eq_i in touching:
                        eq_unassigned[eq_i] -= 1
                        eq_assigned[eq_i] += choice
                        target = eq_specs[eq_i][1]
                        if (
                            eq_assigned[eq_i] > target
                            or eq_assigned[eq_i] + eq_unassigned[eq_i] < target
                        ):
                            feasible = False
                    if feasible:
                        bt(step_i + 1, mines_so_far + choice)
                    for eq_i in touching:
                        eq_assigned[eq_i] -= choice
                        eq_unassigned[eq_i] += 1
                    assignment[vi] = -1

            bt(0, 0)
            states_explored = solver_states + dp_states

            if aborted:
                any_incomplete = True
                limit_reasons.append(
                    f"Component #{comp_idx} dừng do chạm giới hạn max_states={cfg.max_states} hoặc timeout={cfg.timeout_seconds}s."
                )
                comp_results.append(
                    {
                        "componentIndex": comp_idx,
                        "vars": comp_vars,
                        "eqs": comp_eqs,
                        "complete": False,
                        "countsByK": {},
                        "hitsByK": {},
                    }
                )
                continue

            if not counts_by_k:
                return cls._contradiction_result(
                    solver_res,
                    warnings,
                    f"Component #{comp_idx} không có cấu hình mìn hợp lệ nào.",
                    states_explored,
                    t0,
                )

            comp_results.append(
                {
                    "componentIndex": comp_idx,
                    "vars": comp_vars,
                    "eqs": comp_eqs,
                    "complete": True,
                    "countsByK": counts_by_k,
                    "hitsByK": hits_by_k,
                }
            )

        # If ANY component is incomplete -> CANNOT return EXACT!
        if any_incomplete:
            can_attempt_estimation = (
                cfg.allow_estimation
                and (not budget_exhausted)
                and dp_states < cfg.max_states
                and time.monotonic() < deadline
            )
            if can_attempt_estimation:
                est_result = cls._try_bounded_estimation(
                    comp_results=comp_results,
                    non_frontier=non_frontier,
                    remaining_mines=remaining_mines,
                    cfg=cfg,
                    deadline=deadline,
                    states_explored=dp_states,
                )
                states_explored = solver_states + est_result["statesExplored"]
                if est_result["success"]:
                    out_entries = dict(base_entries)
                    est_entries: dict[str, dict[str, Any]] = {}
                    for k, item in est_result["entries"].items():
                        out_entries[k] = item
                        est_entries[k] = item
                    exact_only = {k: v for k, v in base_entries.items() if v["isExact"]}
                    warnings_out = list(warnings)
                    warnings_out.append(cls.ESTIMATION_WARNING)
                    warnings_out.extend(limit_reasons)
                    return {
                        **solver_res,
                        "status": (
                            SolverStatus.PROBABILITY_AVAILABLE.value
                            if solver_res["status"] == SolverStatus.LOGIC_STUCK.value
                            else solver_res["status"]
                        ),
                        "probabilityStatus": ProbabilityStatus.ESTIMATED.value,
                        "cellProbabilities": out_entries,
                        "exactProbabilities": exact_only,
                        "estimatedProbabilities": est_entries,
                        "lowestRiskCells": est_result["lowestRiskCells"],
                        "nonFrontierProbability": est_result["nonFrontierSummary"],
                        "totalSolutions": None,
                        "componentStatistics": est_result["componentStats"],
                        "statesExplored": states_explored,
                        "searchLimitReached": True,
                        "warnings": list(dict.fromkeys(warnings_out)),
                        "elapsedMs": int((time.monotonic() - t0) * 1000),
                    }

            # Otherwise return UNAVAILABLE honestly
            exact_only = {k: v for k, v in base_entries.items() if v["isExact"]}
            warnings_out = list(dict.fromkeys(warnings + limit_reasons))
            unavail_status = (
                SolverStatus.SEARCH_LIMIT_REACHED.value
                if solver_res["status"]
                in (SolverStatus.LOGIC_STUCK.value, SolverStatus.PROBABILITY_AVAILABLE.value, SolverStatus.SEARCH_LIMIT_REACHED.value)
                else solver_res["status"]
            )
            return {
                **solver_res,
                "status": unavail_status,
                "probabilityStatus": ProbabilityStatus.UNAVAILABLE.value,
                "cellProbabilities": base_entries,
                "exactProbabilities": exact_only,
                "estimatedProbabilities": {},
                "lowestRiskCells": [],
                "nonFrontierProbability": {
                    "cellCount": f_count,
                    "mineProbability": None,
                    "safeProbability": None,
                    "expectedMines": None,
                    "isExact": False,
                },
                "totalSolutions": None,
                "componentStatistics": [
                    {
                        "componentIndex": c["componentIndex"],
                        "variableCount": len(c["vars"]),
                        "complete": c["complete"],
                        "validLocalConfigurations": sum(c["countsByK"].values()) if c["complete"] else None,
                    }
                    for c in comp_results
                ],
                "statesExplored": states_explored,
                "searchLimitReached": True,
                "warnings": warnings_out,
                "elapsedMs": int((time.monotonic() - t0) * 1000),
            }

        # Step 4: EXACT DP combining all M completed components + remaining global mine budget + non-frontier
        num_c = len(comp_results)
        prefixes: list[dict[int, int]] = [{0: 1}]
        for c in comp_results:
            if time.monotonic() > deadline:
                return cls._unavailable_timeout(solver_res, base_entries, warnings, states_explored, t0, f_count)
            prefixes.append(_convolve_dists(prefixes[-1], c["countsByK"], remaining_mines))

        suffixes: list[dict[int, int]] = [{} for _ in range(num_c + 1)]
        suffixes[num_c] = {0: 1}
        for i in range(num_c - 1, -1, -1):
            if time.monotonic() > deadline:
                return cls._unavailable_timeout(solver_res, base_entries, warnings, states_explored, t0, f_count)
            suffixes[i] = _convolve_dists(comp_results[i]["countsByK"], suffixes[i + 1], remaining_mines)

        total_comp_dp = prefixes[num_c]

        # Exact total global solutions across all components + non-frontier binomials
        total_solutions = 0
        nf_mine_numerator = 0
        for comp_sum, ways in total_comp_dp.items():
            m_nf = remaining_mines - comp_sum
            if 0 <= m_nf <= f_count:
                nf_ways = math.comb(f_count, m_nf)
                total_solutions += ways * nf_ways
                if m_nf >= 1 and f_count >= 1:
                    nf_mine_numerator += ways * math.comb(f_count - 1, m_nf - 1)

        if total_solutions == 0:
            return cls._contradiction_result(
                solver_res,
                warnings,
                (
                    f"Không tồn tại phân phối mìn hợp lệ nào trên toàn bảng khớp với {remaining_mines} mìn còn lại "
                    f"giữa {num_c} component và {f_count} ô non-frontier."
                ),
                states_explored,
                t0,
            )

        out_entries = dict(base_entries)
        component_stats: list[dict[str, Any]] = []
        uncertain_probs_for_min: list[tuple[tuple[int, int], float]] = []

        for idx, c in enumerate(comp_results):
            if time.monotonic() > deadline:
                return cls._unavailable_timeout(solver_res, base_entries, warnings, states_explored, t0, f_count)
            other_dp = _convolve_dists(prefixes[idx], suffixes[idx + 1], remaining_mines)

            global_ways_by_k: dict[int, int] = {}
            valid_global_ks: list[int] = []
            for k_c in c["countsByK"]:
                w_k = 0
                for s_other, ways_other in other_dp.items():
                    m_nf = remaining_mines - k_c - s_other
                    if 0 <= m_nf <= f_count:
                        w_k += ways_other * math.comb(f_count, m_nf)
                if w_k > 0:
                    global_ways_by_k[k_c] = w_k
                    valid_global_ks.append(k_c)

            component_stats.append(
                {
                    "componentIndex": idx,
                    "variableCount": len(c["vars"]),
                    "minMines": min(valid_global_ks) if valid_global_ks else None,
                    "maxMines": max(valid_global_ks) if valid_global_ks else None,
                    "validLocalConfigurations": sum(c["countsByK"].values()),
                    "complete": True,
                }
            )

            for vi, (r, col) in enumerate(c["vars"]):
                mine_num = sum(c["hitsByK"][k_c][vi] * global_ways_by_k[k_c] for k_c in valid_global_ks)
                p_mine = mine_num / total_solutions
                p_safe = 1.0 - p_mine
                conf = max(p_mine, p_safe)
                out_entries[f"{r},{col}"] = {
                    "row": r,
                    "col": col,
                    "mineProbability": round(p_mine, 6),
                    "safeProbability": round(p_safe, 6),
                    "confidence": round(conf, 6),
                    "calculationMethod": "EXACT_COMPONENT_GLOBAL_DP",
                    "isExact": True,
                    "isDeduction": False,
                    "classification": "UNCERTAIN_FRONTIER",
                    "reason": (
                        f"Tính chính xác trên {len(c['vars'])} ô thuộc Component #{idx} kết hợp ngân sách "
                        f"{remaining_mines} mìn toàn cục ({mine_num}/{total_solutions} cấu hình chứa mìn)."
                    ),
                }
                uncertain_probs_for_min.append(((r, col), p_mine))

        # Exact symmetrical probability for ALL non-frontier cells
        nf_summary: dict[str, Any]
        if f_count > 0:
            nf_p_mine = nf_mine_numerator / total_solutions
            nf_p_safe = 1.0 - nf_p_mine
            nf_conf = max(nf_p_mine, nf_p_safe)
            nf_summary = {
                "cellCount": f_count,
                "mineProbability": round(nf_p_mine, 6),
                "safeProbability": round(nf_p_safe, 6),
                "expectedMines": round(nf_p_mine * f_count, 6),
                "isExact": True,
            }
            for r, col in non_frontier:
                out_entries[f"{r},{col}"] = {
                    "row": r,
                    "col": col,
                    "mineProbability": round(nf_p_mine, 6),
                    "safeProbability": round(nf_p_safe, 6),
                    "confidence": round(nf_conf, 6),
                    "calculationMethod": "EXACT_NON_FRONTIER_DP",
                    "isExact": True,
                    "isDeduction": False,
                    "classification": "UNCERTAIN_NON_FRONTIER",
                    "reason": (
                        f"Tính đối xứng trên {f_count} ô non-frontier kết hợp tổng số mìn còn lại "
                        f"của các component ({nf_mine_numerator}/{total_solutions})."
                    ),
                }
                uncertain_probs_for_min.append(((r, col), nf_p_mine))
        else:
            nf_summary = {
                "cellCount": 0,
                "mineProbability": None,
                "safeProbability": None,
                "expectedMines": 0.0,
                "isExact": True,
            }

        lowest_risk: list[list[int]] = []
        if uncertain_probs_for_min:
            min_p = min(p for _, p in uncertain_probs_for_min)
            lowest_risk = sorted(
                [r, c] for (r, c), p in uncertain_probs_for_min if abs(p - min_p) <= 1e-12
            )

        return {
            **solver_res,
            "probabilityStatus": ProbabilityStatus.EXACT.value,
            "cellProbabilities": out_entries,
            "exactProbabilities": out_entries,
            "estimatedProbabilities": {},
            "lowestRiskCells": lowest_risk,
            "nonFrontierProbability": nf_summary,
            "totalSolutions": total_solutions,
            "componentStatistics": component_stats,
            "statesExplored": states_explored,
            "searchLimitReached": False,
            "warnings": warnings,
            "elapsedMs": int((time.monotonic() - t0) * 1000),
        }

    @classmethod
    def _try_bounded_estimation(
        cls,
        *,
        comp_results: list[dict[str, Any]],
        non_frontier: list[tuple[int, int]],
        remaining_mines: int,
        cfg: ProbabilityConfig,
        deadline: float,
        states_explored: int,
    ) -> dict[str, Any]:
        """Bounded stochastic sampling estimate when component(s) exceed exact limits.

        Never labels output `EXACT`; returns `success=False` -> `UNAVAILABLE` if sampling cannot
        find valid constrained assignments within remaining budget.
        """
        rng = random.Random(cfg.estimation_seed)
        incomplete_comps = [c for c in comp_results if not c["complete"]]
        complete_comps = [c for c in comp_results if c["complete"]]
        f_count = len(non_frontier)

        # Require complete DP dists for completed components to keep budget coherent
        comp_samples: dict[int, list[dict[tuple[int, int], int]]] = {
            c["componentIndex"]: [] for c in incomplete_comps
        }

        for c in incomplete_comps:
            comp_vars = c["vars"]
            comp_eqs = c["eqs"]
            n_vars = len(comp_vars)
            var_index = {pos: i for i, pos in enumerate(comp_vars)}
            eq_specs = [([var_index[p] for p in eq.variables], eq.needed_mines) for eq in comp_eqs]
            var_touching: list[list[int]] = [[] for _ in range(n_vars)]
            for eq_i, (idxs, _) in enumerate(eq_specs):
                for vi in idxs:
                    var_touching[vi].append(eq_i)

            order = sorted(range(n_vars), key=lambda vi: (-len(var_touching[vi]), comp_vars[vi]))
            target_samples = max(10, min(cfg.estimation_samples, 400))
            attempts = 0
            max_sample_tries = target_samples * 8

            while (
                len(comp_samples[c["componentIndex"]]) < target_samples
                and attempts < max_sample_tries
                and states_explored < cfg.max_states
                and time.monotonic() < deadline
            ):
                attempts += 1
                assignment = [-1] * n_vars
                eq_assigned = [0] * len(eq_specs)
                eq_unassigned = [len(idxs) for idxs, _ in eq_specs]
                found_one = False

                def sample_bt(step_i: int, mines_so_far: int) -> bool:
                    nonlocal states_explored, found_one
                    if found_one or states_explored >= cfg.max_states or time.monotonic() >= deadline:
                        return found_one
                    states_explored += 1
                    if mines_so_far > remaining_mines:
                        return False
                    if step_i == n_vars:
                        found_one = True
                        return True
                    vi = order[step_i]
                    choices = [0, 1] if rng.random() < 0.5 else [1, 0]
                    touching = var_touching[vi]
                    for ch in choices:
                        ok = True
                        assignment[vi] = ch
                        for eq_i in touching:
                            eq_unassigned[eq_i] -= 1
                            eq_assigned[eq_i] += ch
                            t = eq_specs[eq_i][1]
                            if eq_assigned[eq_i] > t or eq_assigned[eq_i] + eq_unassigned[eq_i] < t:
                                ok = False
                        if ok and sample_bt(step_i + 1, mines_so_far + ch):
                            return True
                        for eq_i in touching:
                            eq_assigned[eq_i] -= ch
                            eq_unassigned[eq_i] += 1
                        assignment[vi] = -1
                    return False

                if sample_bt(0, 0):
                    comp_samples[c["componentIndex"]].append(
                        {pos: assignment[i] for i, pos in enumerate(comp_vars)}
                    )

            if len(comp_samples[c["componentIndex"]]) < 5:
                return {"success": False, "statesExplored": states_explored}

        entries: dict[str, dict[str, Any]] = {}
        uncertain_min: list[tuple[tuple[int, int], float]] = []
        est_mines_in_comps = 0.0

        for c in incomplete_comps:
            samples = comp_samples[c["componentIndex"]]
            n_s = len(samples)
            for pos in c["vars"]:
                hits = sum(s[pos] for s in samples)
                p_est = hits / n_s
                est_mines_in_comps += p_est
                entries[f"{pos[0]},{pos[1]}"] = {
                    "row": pos[0],
                    "col": pos[1],
                    "mineProbability": round(p_est, 6),
                    "safeProbability": round(1.0 - p_est, 6),
                    "confidence": round(max(p_est, 1.0 - p_est), 6),
                    "calculationMethod": "BOUNDED_SAMPLING_ESTIMATE",
                    "isExact": False,
                    "isDeduction": False,
                    "classification": "ESTIMATED_FRONTIER",
                    "reason": (
                        f"Ước lượng trên {n_s} mẫu hợp lệ của Component #{c['componentIndex']} "
                        "(không phải xác suất chính xác)."
                    ),
                }
                uncertain_min.append((pos, p_est))

        for c in complete_comps:
            total_c = sum(c["countsByK"].values())
            mean_k = sum(k * cnt for k, cnt in c["countsByK"].items()) / max(1, total_c)
            est_mines_in_comps += mean_k
            for vi, pos in enumerate(c["vars"]):
                hits = sum(c["hitsByK"][k][vi] for k in c["countsByK"])
                p_loc = hits / max(1, total_c)
                entries[f"{pos[0]},{pos[1]}"] = {
                    "row": pos[0],
                    "col": pos[1],
                    "mineProbability": round(p_loc, 6),
                    "safeProbability": round(1.0 - p_loc, 6),
                    "confidence": round(max(p_loc, 1.0 - p_loc), 6),
                    "calculationMethod": "LOCAL_COMPONENT_WITH_ESTIMATED_GLOBAL",
                    "isExact": False,
                    "isDeduction": False,
                    "classification": "ESTIMATED_FRONTIER",
                    "reason": (
                        f"Component #{c['componentIndex']} đã duyệt đủ nhưng kết hợp thành phần lớn khác "
                        "nên chỉ ở mức ước lượng toàn cục."
                    ),
                }
                uncertain_min.append((pos, p_loc))

        nf_summary = {
            "cellCount": f_count,
            "mineProbability": None,
            "safeProbability": None,
            "expectedMines": None,
            "isExact": False,
        }
        if f_count > 0:
            est_rem_nf = max(0.0, min(float(f_count), float(remaining_mines) - est_mines_in_comps))
            nf_p = est_rem_nf / f_count
            nf_summary = {
                "cellCount": f_count,
                "mineProbability": round(nf_p, 6),
                "safeProbability": round(1.0 - nf_p, 6),
                "expectedMines": round(est_rem_nf, 6),
                "isExact": False,
            }
            for pos in non_frontier:
                entries[f"{pos[0]},{pos[1]}"] = {
                    "row": pos[0],
                    "col": pos[1],
                    "mineProbability": round(nf_p, 6),
                    "safeProbability": round(1.0 - nf_p, 6),
                    "confidence": round(max(nf_p, 1.0 - nf_p), 6),
                    "calculationMethod": "ESTIMATED_NON_FRONTIER",
                    "isExact": False,
                    "isDeduction": False,
                    "classification": "ESTIMATED_NON_FRONTIER",
                    "reason": "Ước lượng non-frontier từ phân bố mẫu (isExact=false).",
                }
                uncertain_min.append((pos, nf_p))

        lowest_risk: list[list[int]] = []
        if uncertain_min:
            min_p = min(p for _, p in uncertain_min)
            lowest_risk = sorted([r, c] for (r, c), p in uncertain_min if abs(p - min_p) <= 1e-12)

        comp_stats = [
            {
                "componentIndex": c["componentIndex"],
                "variableCount": len(c["vars"]),
                "complete": c["complete"],
                "validLocalConfigurations": (
                    sum(c["countsByK"].values())
                    if c["complete"]
                    else len(comp_samples[c["componentIndex"]])
                ),
            }
            for c in comp_results
        ]
        return {
            "success": True,
            "entries": entries,
            "lowestRiskCells": lowest_risk,
            "nonFrontierSummary": nf_summary,
            "componentStats": comp_stats,
            "statesExplored": states_explored,
        }

    @classmethod
    def _unavailable_timeout(
        cls,
        solver_res: dict[str, Any],
        base_entries: dict[str, dict[str, Any]],
        warnings: list[str],
        states_explored: int,
        t0: float,
        f_count: int,
    ) -> dict[str, Any]:
        exact_only = {k: v for k, v in base_entries.items() if v["isExact"]}
        return {
            **solver_res,
            "status": SolverStatus.SEARCH_LIMIT_REACHED.value,
            "probabilityStatus": ProbabilityStatus.UNAVAILABLE.value,
            "cellProbabilities": base_entries,
            "exactProbabilities": exact_only,
            "estimatedProbabilities": {},
            "lowestRiskCells": [],
            "nonFrontierProbability": {
                "cellCount": f_count,
                "mineProbability": None,
                "safeProbability": None,
                "expectedMines": None,
                "isExact": False,
            },
            "totalSolutions": None,
            "componentStatistics": [],
            "statesExplored": states_explored,
            "searchLimitReached": True,
            "warnings": list(dict.fromkeys(warnings + ["Hết thời gian khi kết hợp phân phối xác suất."])),
            "elapsedMs": int((time.monotonic() - t0) * 1000),
        }

    @classmethod
    def _contradiction_result(
        cls,
        solver_res: dict[str, Any],
        warnings: list[str],
        message: str,
        states_explored: int,
        t0: float,
    ) -> dict[str, Any]:
        return {
            **solver_res,
            "status": SolverStatus.CONTRADICTION.value,
            "message": message,
            "probabilityStatus": ProbabilityStatus.UNAVAILABLE.value,
            "cellProbabilities": {},
            "exactProbabilities": {},
            "estimatedProbabilities": {},
            "lowestRiskCells": [],
            "nonFrontierProbability": None,
            "totalSolutions": 0,
            "componentStatistics": [],
            "statesExplored": states_explored,
            "warnings": warnings,
            "elapsedMs": int((time.monotonic() - t0) * 1000),
        }
