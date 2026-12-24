"""Phase 5 — Basic and Advanced Minesweeper Solver (UI- and Ground-Truth-Independent).

Operates strictly on observable board state (`width`, `height`, `mineCount`, `revealedCells`
with number values `0..8`, optional `flaggedCells` respecting `trustPlayerFlags=False` default).
NEVER accesses `BoardModel.mines`, `_board.mines`, `minePositions`, or `MinesweeperEngine`
hidden state.
"""

from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Iterable, Mapping, Sequence


class SolverStatus(str, Enum):
    INVALID_INPUT = "INVALID_INPUT"
    CONTRADICTION = "CONTRADICTION"
    SAFE_CELLS_FOUND = "SAFE_CELLS_FOUND"
    MINES_FOUND = "MINES_FOUND"
    LOGIC_STUCK = "LOGIC_STUCK"
    PROBABILITY_AVAILABLE = "PROBABILITY_AVAILABLE"
    SEARCH_LIMIT_REACHED = "SEARCH_LIMIT_REACHED"
    SOLVED = "SOLVED"


@dataclass(frozen=True)
class SolverConfig:
    trust_player_flags: bool = False
    max_states: int = 25_000
    timeout_seconds: float = 1.5
    max_component_vars: int = 28
    report_probability_available: bool = False


@dataclass
class SolutionStep:
    stepNumber: int
    technique: str
    affectedCells: list[list[int]]
    safeCells: list[list[int]]
    mineCells: list[list[int]]
    explanation: str
    constraintReferences: list[dict[str, Any]]
    isDeduction: bool
    isProbability: bool
    isGuess: bool
    isContradiction: bool
    boardStateAfterStep: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "stepNumber": self.stepNumber,
            "technique": self.technique,
            "affectedCells": self.affectedCells,
            "safeCells": self.safeCells,
            "mineCells": self.mineCells,
            "explanation": self.explanation,
            "constraintReferences": self.constraintReferences,
            "isDeduction": self.isDeduction,
            "isProbability": self.isProbability,
            "isGuess": self.isGuess,
            "isContradiction": self.isContradiction,
            "boardStateAfterStep": self.boardStateAfterStep,
        }


@dataclass(frozen=True)
class _Constraint:
    source: tuple[int, int]
    original_number: int
    variables: frozenset[tuple[int, int]]
    needed_mines: int
    trusted_flag_refs: tuple[tuple[int, int], ...] = ()

    def to_ref(self) -> dict[str, Any]:
        ref: dict[str, Any] = {
            "cell": [self.source[0], self.source[1]],
            "number": self.original_number,
            "remainingMinesNeeded": self.needed_mines,
            "variables": sorted([[r, c] for r, c in self.variables]),
        }
        if self.trusted_flag_refs:
            ref["assumedPlayerFlags"] = sorted([[r, c] for r, c in self.trusted_flag_refs])
        return ref


def _neighbors(r: int, c: int, width: int, height: int) -> list[tuple[int, int]]:
    out: list[tuple[int, int]] = []
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            if dr == 0 and dc == 0:
                continue
            nr, nc = r + dr, c + dc
            if 0 <= nr < height and 0 <= nc < width:
                out.append((nr, nc))
    return out


def _sorted_coords(cells: Iterable[tuple[int, int]]) -> list[list[int]]:
    return sorted([[r, c] for r, c in set(cells)])


def _parse_and_validate_inputs(
    *,
    width: int,
    height: int,
    mine_count: int,
    adjacent_mine_counts: Sequence[Sequence[int | None]] | None = None,
    revealed_cells: Iterable[Sequence[int]] | None = None,
    revealed_values: Mapping[tuple[int, int], int] | None = None,
    flagged_cells: Iterable[Sequence[int]] | None = None,
) -> tuple[
    dict[tuple[int, int], int] | None,
    set[tuple[int, int]],
    str | None,
]:
    if isinstance(width, bool) or not isinstance(width, int) or width < 1 or width > 60:
        return None, set(), f"Invalid width: {width!r} (expected int in 1..60)."
    if isinstance(height, bool) or not isinstance(height, int) or height < 1 or height > 50:
        return None, set(), f"Invalid height: {height!r} (expected int in 1..50)."
    if (
        isinstance(mine_count, bool)
        or not isinstance(mine_count, int)
        or mine_count < 0
        or mine_count > width * height
    ):
        return None, set(), f"Invalid mineCount: {mine_count!r} for {width}×{height} board."
    if width * height > 0 and mine_count == width * height and mine_count > 0:
        return None, set(), "mineCount cannot equal total cells."

    revealed: dict[tuple[int, int], int] = {}

    if adjacent_mine_counts is not None:
        if len(adjacent_mine_counts) != height:
            return None, set(), (
                f"adjacentMineCounts row count ({len(adjacent_mine_counts)}) != height ({height})."
            )
        for r, row in enumerate(adjacent_mine_counts):
            if len(row) != width:
                return None, set(), (
                    f"adjacentMineCounts row {r} length ({len(row)}) != width ({width})."
                )
            for c, val in enumerate(row):
                if val is None:
                    continue
                if isinstance(val, bool) or not isinstance(val, int):
                    return None, set(), f"Invalid cell value {val!r} at ({r}, {c})."
                max_adj = len(_neighbors(r, c, width, height))
                if val < 0 or val > max_adj:
                    return None, set(), (
                        f"Cell ({r}, {c}) number {val} out of valid neighbor range 0..{max_adj}."
                    )
                revealed[(r, c)] = val

    if revealed_values is not None:
        for pos, val in revealed_values.items():
            if not isinstance(pos, (tuple, list)) or len(pos) != 2:
                return None, set(), f"Invalid coordinate {pos!r} in revealed_values."
            r, c = pos[0], pos[1]
            if not (isinstance(r, int) and isinstance(c, int) and 0 <= r < height and 0 <= c < width):
                return None, set(), f"Revealed coordinate ({r}, {c}) out of bounds."
            if isinstance(val, bool) or not isinstance(val, int):
                return None, set(), f"Invalid revealed number {val!r} at ({r}, {c})."
            max_adj = len(_neighbors(r, c, width, height))
            if val < 0 or val > max_adj:
                return None, set(), (
                    f"Cell ({r}, {c}) number {val} out of valid neighbor range 0..{max_adj}."
                )
            if (r, c) in revealed and revealed[(r, c)] != val:
                return None, set(), f"Conflicting number values provided for revealed cell ({r}, {c})."
            revealed[(r, c)] = val

    if revealed_cells is not None:
        for pos in revealed_cells:
            if not isinstance(pos, (tuple, list)) or len(pos) != 2:
                return None, set(), f"Invalid coordinate {pos!r} in revealedCells."
            r, c = pos[0], pos[1]
            if not (isinstance(r, int) and isinstance(c, int) and 0 <= r < height and 0 <= c < width):
                return None, set(), f"Revealed coordinate ({r}, {c}) out of bounds."
            if (r, c) not in revealed:
                return None, set(), (
                    f"Revealed cell ({r}, {c}) is missing its adjacent mine number in adjacentMineCounts."
                )

    flags: set[tuple[int, int]] = set()
    if flagged_cells is not None:
        for pos in flagged_cells:
            if not isinstance(pos, (tuple, list)) or len(pos) != 2:
                return None, set(), f"Invalid coordinate {pos!r} in flaggedCells."
            r, c = pos[0], pos[1]
            if not (isinstance(r, int) and isinstance(c, int) and 0 <= r < height and 0 <= c < width):
                return None, set(), f"Flagged coordinate ({r}, {c}) out of bounds."
            flags.add((r, c))

    return revealed, flags, None


class MinesweeperSolver:
    """Constraint-based Minesweeper Solver using observable clues only."""

    TRUST_WARNING = (
        "Cảnh báo: Kết quả phân tích phụ thuộc vào độ chính xác của các cờ do người chơi đặt "
        "(trustPlayerFlags = true)."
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
        known_mines: Iterable[Sequence[int]] | None = None,
        known_safe: Iterable[Sequence[int]] | None = None,
        config: SolverConfig | None = None,
    ) -> dict[str, Any]:
        """Analyze one observable Minesweeper state snapshot without touching ground truth."""
        cfg = config or SolverConfig()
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
            return cls._error_response(
                status=SolverStatus.INVALID_INPUT,
                message=err or "Invalid input.",
                trust_flags=cfg.trust_player_flags,
                elapsed_ms=int((time.monotonic() - t0) * 1000),
            )

        warnings: list[str] = []
        assumed_flag_mines: set[tuple[int, int]] = set()
        if cfg.trust_player_flags:
            warnings.append(cls.TRUST_WARNING)
            assumed_flag_mines = set(player_flags)

        base_known_mines: set[tuple[int, int]] = set(assumed_flag_mines)
        if known_mines is not None:
            for pos in known_mines:
                base_known_mines.add((int(pos[0]), int(pos[1])))

        base_known_safe: set[tuple[int, int]] = set()
        if known_safe is not None:
            for pos in known_safe:
                base_known_safe.add((int(pos[0]), int(pos[1])))

        result = cls._solve_snapshot(
            width=width,
            height=height,
            mine_count=mine_count,
            revealed=revealed,
            assumed_flag_mines=assumed_flag_mines,
            initial_known_mines=base_known_mines,
            initial_known_safe=base_known_safe,
            cfg=cfg,
            deadline=deadline,
            t0=t0,
            warnings=warnings,
            check_flag_culprit=cfg.trust_player_flags and bool(assumed_flag_mines),
        )
        return result

    @classmethod
    def _solve_snapshot(
        cls,
        *,
        width: int,
        height: int,
        mine_count: int,
        revealed: dict[tuple[int, int], int],
        assumed_flag_mines: set[tuple[int, int]],
        initial_known_mines: set[tuple[int, int]],
        initial_known_safe: set[tuple[int, int]],
        cfg: SolverConfig,
        deadline: float,
        t0: float,
        warnings: list[str],
        check_flag_culprit: bool,
    ) -> dict[str, Any]:
        steps: list[SolutionStep] = []
        techniques_used: list[str] = []
        deduced_mines: set[tuple[int, int]] = set(initial_known_mines)
        deduced_safe: set[tuple[int, int]] = set(initial_known_safe)
        states_explored = 0
        search_limit_reached = False
        contradiction_details: dict[str, Any] | None = None

        def record_technique(name: str) -> None:
            if name not in techniques_used:
                techniques_used.append(name)

        def snapshot_state() -> dict[str, Any]:
            return {
                "knownSafeCells": _sorted_coords(deduced_safe - set(revealed.keys())),
                "knownMineCells": _sorted_coords(deduced_mines - assumed_flag_mines),
                "assumedFlagMines": _sorted_coords(assumed_flag_mines),
            }

        def add_step(
            *,
            technique: str,
            safe_cells: Iterable[tuple[int, int]] = (),
            mine_cells: Iterable[tuple[int, int]] = (),
            explanation: str,
            refs: list[dict[str, Any]] | None = None,
            is_deduction: bool = True,
            is_contradiction: bool = False,
        ) -> None:
            s_list = _sorted_coords(safe_cells)
            m_list = _sorted_coords(mine_cells)
            aff = _sorted_coords(list(safe_cells) + list(mine_cells))
            if not aff and refs:
                aff = _sorted_coords([tuple(ref["cell"]) for ref in refs if "cell" in ref])
            steps.append(
                SolutionStep(
                    stepNumber=len(steps) + 1,
                    technique=technique,
                    affectedCells=aff,
                    safeCells=s_list,
                    mineCells=m_list,
                    explanation=explanation,
                    constraintReferences=refs or [],
                    isDeduction=is_deduction,
                    isProbability=False,
                    isGuess=False,
                    isContradiction=is_contradiction,
                    boardStateAfterStep=snapshot_state(),
                )
            )

        # Validate trusted flags against revealed cells & total mines
        overlap_flags = sorted(pos for pos in assumed_flag_mines if pos in revealed)
        if overlap_flags:
            record_technique("CONTRADICTION_DETECTED")
            msg = (
                f"Mâu thuẫn do giả định cờ của người chơi tại {_sorted_coords(overlap_flags)}: "
                "ô đã được mở an toàn không thể đồng thời là mìn."
            )
            add_step(
                technique="CONTRADICTION_DETECTED",
                explanation=msg,
                refs=[{"assumedPlayerFlags": _sorted_coords(overlap_flags)}],
                is_deduction=False,
                is_contradiction=True,
            )
            return cls._build_final_result(
                status=SolverStatus.CONTRADICTION,
                width=width,
                height=height,
                mine_count=mine_count,
                revealed=revealed,
                deduced_safe=set(),
                deduced_mines=set(),
                assumed_flag_mines=assumed_flag_mines,
                steps=steps,
                techniques_used=techniques_used,
                warnings=warnings,
                trust_flags=cfg.trust_player_flags,
                states_explored=0,
                search_limit_reached=False,
                elapsed_ms=int((time.monotonic() - t0) * 1000),
                explanation=msg,
                contradiction_flags=_sorted_coords(overlap_flags),
            )

        if len(deduced_mines) > mine_count:
            msg = (
                f"Mâu thuẫn: số mìn giả định ({len(deduced_mines)}) vượt quá mineCount ({mine_count})."
            )
            if assumed_flag_mines:
                msg += f" Kiểm tra lại cờ người chơi đặt tại {_sorted_coords(assumed_flag_mines)}."
            record_technique("CONTRADICTION_DETECTED")
            add_step(
                technique="CONTRADICTION_DETECTED",
                explanation=msg,
                refs=[{"assumedPlayerFlags": _sorted_coords(assumed_flag_mines)}]
                if assumed_flag_mines
                else [],
                is_deduction=False,
                is_contradiction=True,
            )
            return cls._build_final_result(
                status=SolverStatus.CONTRADICTION,
                width=width,
                height=height,
                mine_count=mine_count,
                revealed=revealed,
                deduced_safe=set(),
                deduced_mines=set(),
                assumed_flag_mines=assumed_flag_mines,
                steps=steps,
                techniques_used=techniques_used,
                warnings=warnings,
                trust_flags=cfg.trust_player_flags,
                states_explored=0,
                search_limit_reached=False,
                elapsed_ms=int((time.monotonic() - t0) * 1000),
                explanation=msg,
                contradiction_flags=_sorted_coords(assumed_flag_mines),
            )

        # Iterative fixed-point propagation over observable snapshot
        all_board_cells = {(r, c) for r in range(height) for c in range(width)}
        probability_feasible_ready = False

        while True:
            if time.monotonic() > deadline:
                search_limit_reached = True
                break

            constraints: list[_Constraint] = []
            contradiction_found = False

            # Build reduced constraints per revealed numbered cell
            for (r, c), num in sorted(revealed.items()):
                neighs = _neighbors(r, c, width, height)
                unknown_vars: set[tuple[int, int]] = set()
                mine_neighbors = 0
                flag_refs: list[tuple[int, int]] = []
                for pos in neighs:
                    if pos in deduced_mines:
                        mine_neighbors += 1
                        if pos in assumed_flag_mines:
                            flag_refs.append(pos)
                    elif pos not in revealed and pos not in deduced_safe:
                        unknown_vars.add(pos)

                needed = num - mine_neighbors
                if needed < 0 or needed > len(unknown_vars):
                    contradiction_found = True
                    culprit_flags: list[tuple[int, int]] = []
                    if check_flag_culprit and flag_refs:
                        # Check whether ignoring player flags removes contradiction
                        probe = cls._solve_snapshot(
                            width=width,
                            height=height,
                            mine_count=mine_count,
                            revealed=revealed,
                            assumed_flag_mines=set(),
                            initial_known_mines=set(initial_known_mines - assumed_flag_mines),
                            initial_known_safe=set(initial_known_safe),
                            cfg=SolverConfig(
                                trust_player_flags=False,
                                max_states=min(5000, cfg.max_states),
                                timeout_seconds=min(0.4, cfg.timeout_seconds),
                            ),
                            deadline=min(deadline, time.monotonic() + 0.4),
                            t0=t0,
                            warnings=[],
                            check_flag_culprit=False,
                        )
                        if probe["status"] != SolverStatus.CONTRADICTION.value:
                            culprit_flags = list(flag_refs)

                    msg = (
                        f"Mâu thuẫn tại ô ({r}, {c}) có số {num}: cần thêm {needed} mìn "
                        f"nhưng chỉ có {len(unknown_vars)} ô khả dụng xung quanh."
                    )
                    if culprit_flags:
                        msg += f" Nguyên nhân do giả định cờ người chơi đặt sai tại {_sorted_coords(culprit_flags)}."
                    elif flag_refs and check_flag_culprit:
                        msg += f" Có liên quan tới giả định cờ tại {_sorted_coords(flag_refs)}."

                    record_technique("CONTRADICTION_DETECTED")
                    add_step(
                        technique="CONTRADICTION_DETECTED",
                        explanation=msg,
                        refs=[
                            {
                                "cell": [r, c],
                                "number": num,
                                "remainingMinesNeeded": needed,
                                "assumedPlayerFlags": _sorted_coords(flag_refs),
                            }
                        ],
                        is_deduction=False,
                        is_contradiction=True,
                    )
                    contradiction_details = {
                        "message": msg,
                        "flags": _sorted_coords(culprit_flags or flag_refs),
                    }
                    break

                if unknown_vars:
                    constraints.append(
                        _Constraint(
                            source=(r, c),
                            original_number=num,
                            variables=frozenset(unknown_vars),
                            needed_mines=needed,
                            trusted_flag_refs=tuple(sorted(flag_refs)),
                        )
                    )

            if contradiction_found:
                break

            progress = False

            # --- Tier 1: Basic Number Rule (All Safe / All Mines) ---
            for eq in constraints:
                if eq.needed_mines == 0:
                    new_safe = set(eq.variables) - deduced_safe
                    if new_safe:
                        deduced_safe.update(new_safe)
                        record_technique("BASIC_ALL_SAFE")
                        add_step(
                            technique="BASIC_ALL_SAFE",
                            safe_cells=new_safe,
                            explanation=(
                                f"Ô số ({eq.source[0]}, {eq.source[1]}) = {eq.original_number} "
                                f"đã đủ số mìn lân cận nên {len(new_safe)} ô còn lại chắc chắn an toàn."
                            ),
                            refs=[eq.to_ref()],
                        )
                        progress = True
                elif eq.needed_mines == len(eq.variables):
                    new_mines = set(eq.variables) - deduced_mines
                    if new_mines:
                        deduced_mines.update(new_mines)
                        record_technique("BASIC_ALL_MINES")
                        add_step(
                            technique="BASIC_ALL_MINES",
                            mine_cells=new_mines,
                            explanation=(
                                f"Ô số ({eq.source[0]}, {eq.source[1]}) = {eq.original_number} "
                                f"cần đúng {eq.needed_mines} mìn trong {len(eq.variables)} ô chưa mở "
                                "nên toàn bộ các ô này đều là mìn."
                            ),
                            refs=[eq.to_ref()],
                        )
                        progress = True

            if progress:
                continue

            # --- Tier 2: Intermediate (Subset Rule & General Overlapping Constraints + Constraint Propagation) ---
            # Deduplicate identical variable sets first, checking consistency!
            eq_by_vars: dict[frozenset[tuple[int, int]], _Constraint] = {}
            for eq in constraints:
                existing = eq_by_vars.get(eq.variables)
                if existing is not None:
                    if existing.needed_mines != eq.needed_mines:
                        msg = (
                            f"Mâu thuẫn ràng buộc giữa ({existing.source[0]}, {existing.source[1]}) "
                            f"và ({eq.source[0]}, {eq.source[1]}) trên cùng tập ô biến."
                        )
                        record_technique("CONTRADICTION_DETECTED")
                        add_step(
                            technique="CONTRADICTION_DETECTED",
                            explanation=msg,
                            refs=[existing.to_ref(), eq.to_ref()],
                            is_deduction=False,
                            is_contradiction=True,
                        )
                        contradiction_details = {"message": msg, "flags": []}
                        contradiction_found = True
                        break
                else:
                    eq_by_vars[eq.variables] = eq

            if contradiction_found:
                break

            unique_eqs = list(eq_by_vars.values())
            n_eq = len(unique_eqs)
            derived_constraints: list[_Constraint] = list(unique_eqs)

            # Single pass over pairs for Subset & General Overlapping algebraic bounds
            # Plus transitive propagation up to bounded extra equations
            for i in range(n_eq):
                if progress:
                    break
                e1 = unique_eqs[i]
                for j in range(n_eq):
                    if i == j:
                        continue
                    e2 = unique_eqs[j]
                    v1, k1 = e1.variables, e1.needed_mines
                    v2, k2 = e2.variables, e2.needed_mines
                    overlap = v1 & v2
                    if not overlap:
                        continue

                    if len(v1) < len(v2) and v1.issubset(v2):
                        diff = v2 - v1
                        dk = k2 - k1
                        if dk < 0 or dk > len(diff):
                            msg = (
                                f"Mâu thuẫn Tập con (Subset) giữa ({e1.source[0]}, {e1.source[1]}) "
                                f"và ({e2.source[0]}, {e2.source[1]}): phần hiệu cần {dk} mìn trên {len(diff)} ô."
                            )
                            record_technique("CONTRADICTION_DETECTED")
                            add_step(
                                technique="CONTRADICTION_DETECTED",
                                explanation=msg,
                                refs=[e1.to_ref(), e2.to_ref()],
                                is_deduction=False,
                                is_contradiction=True,
                            )
                            contradiction_details = {"message": msg, "flags": []}
                            contradiction_found = True
                            break

                        if dk == 0:
                            deduced_safe.update(diff)
                            record_technique("SUBSET_RULE")
                            add_step(
                                technique="SUBSET_RULE",
                                safe_cells=diff,
                                explanation=(
                                    f"Quy tắc tập con (Subset): nhóm biến của ({e1.source[0]}, {e1.source[1]}) "
                                    f"nằm trong ({e2.source[0]}, {e2.source[1]}) với cùng {k1} mìn, "
                                    f"suy ra {len(diff)} ô phần bù chắc chắn an toàn."
                                ),
                                refs=[e1.to_ref(), e2.to_ref()],
                            )
                            progress = True
                            break
                        if dk == len(diff):
                            deduced_mines.update(diff)
                            record_technique("SUBSET_RULE")
                            add_step(
                                technique="SUBSET_RULE",
                                mine_cells=diff,
                                explanation=(
                                    f"Quy tắc tập con (Subset): chênh lệch giữa ({e2.source[0]}, {e2.source[1]}) "
                                    f"và ({e1.source[0]}, {e1.source[1]}) là {dk} mìn đúng bằng {len(diff)} ô phần bù."
                                ),
                                refs=[e1.to_ref(), e2.to_ref()],
                            )
                            progress = True
                            break
                        # Store derived subset equation for multi-step constraint propagation
                        if diff not in eq_by_vars:
                            derived_constraints.append(
                                _Constraint(
                                    source=e2.source,
                                    original_number=e2.original_number,
                                    variables=diff,
                                    needed_mines=dk,
                                )
                            )
                    else:
                        # General Overlapping Constraint identity:
                        # mines(S) - mines(U) = k2 - k1 where S = V2 \ V1, U = V1 \ V2
                        s_cells = v2 - v1
                        u_cells = v1 - v2
                        if s_cells and u_cells and (k2 - k1) > len(s_cells):
                            msg = (
                                f"Mâu thuẫn chồng lấn (Overlapping) giữa ({e1.source[0]}, {e1.source[1]}) "
                                f"và ({e2.source[0]}, {e2.source[1]}): hiệu số mìn ({k2 - k1}) vượt quá "
                                f"số ô ngoài phần giao ({len(s_cells)})."
                            )
                            record_technique("CONTRADICTION_DETECTED")
                            add_step(
                                technique="CONTRADICTION_DETECTED",
                                explanation=msg,
                                refs=[e1.to_ref(), e2.to_ref()],
                                is_deduction=False,
                                is_contradiction=True,
                            )
                            contradiction_details = {"message": msg, "flags": []}
                            contradiction_found = True
                            break
                        if s_cells and u_cells and (k2 - k1) == len(s_cells):
                            new_m = s_cells - deduced_mines
                            new_s = u_cells - deduced_safe
                            if new_m or new_s:
                                deduced_mines.update(new_m)
                                deduced_safe.update(new_s)
                                record_technique("OVERLAPPING_CONSTRAINTS")
                                add_step(
                                    technique="OVERLAPPING_CONSTRAINTS",
                                    safe_cells=new_s,
                                    mine_cells=new_m,
                                    explanation=(
                                        f"Ràng buộc chồng lấn giữa ({e1.source[0]}, {e1.source[1]}) và "
                                        f"({e2.source[0]}, {e2.source[1]}): chênh lệch {k2 - k1} mìn bằng "
                                        f"đúng số ô bên ngoài phần giao ({len(s_cells)}), suy ra toàn bộ S là mìn "
                                        "và toàn bộ U an toàn."
                                    ),
                                    refs=[e1.to_ref(), e2.to_ref()],
                                )
                                progress = True
                                break

            if contradiction_found:
                break
            if progress:
                continue

            # Tier 2b: Constraint Propagation across derived reduced constraints (both directions)
            if len(derived_constraints) > n_eq:
                for de in derived_constraints[n_eq:]:
                    for base_eq in unique_eqs:
                        if de.variables == base_eq.variables:
                            continue
                        if de.variables.issubset(base_eq.variables):
                            small, large = de, base_eq
                        elif base_eq.variables.issubset(de.variables):
                            small, large = base_eq, de
                        else:
                            continue
                        rem = large.variables - small.variables
                        rk = large.needed_mines - small.needed_mines
                        if rk == 0 and (rem - deduced_safe):
                            new_s = rem - deduced_safe
                            deduced_safe.update(new_s)
                            record_technique("CONSTRAINT_PROPAGATION")
                            add_step(
                                technique="CONSTRAINT_PROPAGATION",
                                safe_cells=new_s,
                                explanation=(
                                    f"Lan truyền ràng buộc từ phương trình rút gọn quanh ({small.source[0]}, {small.source[1]}) "
                                    f"với ({large.source[0]}, {large.source[1]}) chỉ ra {len(new_s)} ô an toàn."
                                ),
                                refs=[small.to_ref(), large.to_ref()],
                            )
                            progress = True
                            break
                        if rk == len(rem) and (rem - deduced_mines):
                            new_m = rem - deduced_mines
                            deduced_mines.update(new_m)
                            record_technique("CONSTRAINT_PROPAGATION")
                            add_step(
                                technique="CONSTRAINT_PROPAGATION",
                                mine_cells=new_m,
                                explanation=(
                                    f"Lan truyền ràng buộc giữa ({small.source[0]}, {small.source[1]}) và "
                                    f"({large.source[0]}, {large.source[1]}) xác định {len(new_m)} ô là mìn."
                                ),
                                refs=[small.to_ref(), large.to_ref()],
                            )
                            progress = True
                            break
                    if progress:
                        break
            if progress:
                continue

            # --- Tier 3: Global Remaining Mine Count Rule ---
            unknown_board_cells = sorted(
                all_board_cells - set(revealed.keys()) - deduced_mines - deduced_safe
            )
            remaining_mines_global = mine_count - len(deduced_mines)

            if remaining_mines_global < 0 or remaining_mines_global > len(unknown_board_cells):
                msg = (
                    f"Mâu thuẫn tổng số mìn toàn bảng: cần {remaining_mines_global} mìn còn lại "
                    f"cho {len(unknown_board_cells)} ô khả dụng."
                )
                culprit = _sorted_coords(assumed_flag_mines) if assumed_flag_mines else []
                if culprit:
                    msg += f" Kiểm tra giả định cờ tại {culprit}."
                record_technique("CONTRADICTION_DETECTED")
                add_step(
                    technique="CONTRADICTION_DETECTED",
                    explanation=msg,
                    refs=[{"remainingMines": remaining_mines_global, "availableCells": len(unknown_board_cells)}],
                    is_deduction=False,
                    is_contradiction=True,
                )
                contradiction_details = {"message": msg, "flags": culprit}
                break

            if unknown_board_cells:
                if remaining_mines_global == 0:
                    deduced_safe.update(unknown_board_cells)
                    record_technique("MINE_COUNT_RULE")
                    add_step(
                        technique="MINE_COUNT_RULE",
                        safe_cells=unknown_board_cells,
                        explanation=(
                            f"Đã xác định đủ {mine_count} mìn của bản đồ nên toàn bộ "
                            f"{len(unknown_board_cells)} ô chưa mở còn lại đều an toàn."
                        ),
                        refs=[{"remainingMines": 0, "remainingUnknown": len(unknown_board_cells)}],
                    )
                    progress = True
                elif remaining_mines_global == len(unknown_board_cells):
                    deduced_mines.update(unknown_board_cells)
                    record_technique("MINE_COUNT_RULE")
                    add_step(
                        technique="MINE_COUNT_RULE",
                        mine_cells=unknown_board_cells,
                        explanation=(
                            f"Số mìn còn lại ({remaining_mines_global}) bằng đúng số ô chưa mở còn lại "
                            "nên tất cả đều là mìn."
                        ),
                        refs=[{"remainingMines": remaining_mines_global}],
                    )
                    progress = True

            if progress:
                continue

            # --- Tier 4: Component Decomposition & Bounded Backtracking ---
            if unique_eqs:
                bt_outcome = cls._solve_components_backtracking(
                    constraints=unique_eqs,
                    all_unknown_cells=unknown_board_cells,
                    remaining_mines=remaining_mines_global,
                    cfg=cfg,
                    deadline=deadline,
                    current_states=states_explored,
                )
                states_explored = bt_outcome["statesExplored"]
                if bt_outcome["contradiction"]:
                    culprit_flags_bt: list[list[int]] = []
                    if check_flag_culprit and assumed_flag_mines:
                        probe = cls._solve_snapshot(
                            width=width,
                            height=height,
                            mine_count=mine_count,
                            revealed=revealed,
                            assumed_flag_mines=set(),
                            initial_known_mines=set(initial_known_mines - assumed_flag_mines),
                            initial_known_safe=set(initial_known_safe),
                            cfg=SolverConfig(
                                trust_player_flags=False,
                                max_states=min(8000, cfg.max_states),
                                timeout_seconds=min(0.5, cfg.timeout_seconds),
                            ),
                            deadline=min(deadline, time.monotonic() + 0.5),
                            t0=t0,
                            warnings=[],
                            check_flag_culprit=False,
                        )
                        if probe["status"] != SolverStatus.CONTRADICTION.value:
                            culprit_flags_bt = _sorted_coords(assumed_flag_mines)

                    msg = bt_outcome["contradictionMessage"]
                    if culprit_flags_bt:
                        msg += f" Mâu thuẫn phát sinh từ giả định cờ người chơi tại {culprit_flags_bt}."
                    record_technique("CONTRADICTION_DETECTED")
                    add_step(
                        technique="CONTRADICTION_DETECTED",
                        explanation=msg,
                        refs=bt_outcome.get("refs", []),
                        is_deduction=False,
                        is_contradiction=True,
                    )
                    contradiction_details = {"message": msg, "flags": culprit_flags_bt}
                    break

                if bt_outcome["searchLimitReached"]:
                    search_limit_reached = True

                bt_safe = set(bt_outcome["forcedSafe"]) - deduced_safe
                bt_mines = set(bt_outcome["forcedMines"]) - deduced_mines
                if bt_safe or bt_mines:
                    deduced_safe.update(bt_safe)
                    deduced_mines.update(bt_mines)
                    record_technique("COMPONENT_BACKTRACKING")
                    add_step(
                        technique="COMPONENT_BACKTRACKING",
                        safe_cells=bt_safe,
                        mine_cells=bt_mines,
                        explanation=bt_outcome["explanation"],
                        refs=bt_outcome.get("refs", []),
                    )
                    progress = True
                    continue

                if bt_outcome["allComponentsComplete"]:
                    probability_feasible_ready = True

            break

        # Determine final standardized SolverStatus
        new_safe_for_player = deduced_safe - set(revealed.keys()) - initial_known_safe
        new_mines_for_player = deduced_mines - assumed_flag_mines - initial_known_mines
        total_safe_board = width * height - mine_count
        unresolved_cells = all_board_cells - set(revealed.keys()) - deduced_mines - deduced_safe

        if contradiction_details is not None:
            status = SolverStatus.CONTRADICTION
            summary = contradiction_details["message"]
            c_flags = contradiction_details["flags"]
        elif len(revealed) >= total_safe_board and mine_count >= 0:
            status = SolverStatus.SOLVED
            summary = "Tất cả ô an toàn của bảng đã được mở hoàn tất."
            c_flags = []
        elif not unresolved_cells and (deduced_safe or deduced_mines):
            # All remaining unrevealed cells are cleanly classified as safe or mine
            if new_safe_for_player:
                status = SolverStatus.SAFE_CELLS_FOUND
                summary = f"Tìm thấy {len(new_safe_for_player)} ô chắc chắn an toàn (toàn bộ phần còn lại đã xác định)."
            else:
                status = SolverStatus.SOLVED
                summary = "Toàn bộ các ô chưa mở còn lại đều đã được xác định trạng thái."
            c_flags = []
        elif new_safe_for_player:
            status = SolverStatus.SAFE_CELLS_FOUND
            summary = (
                f"Tìm thấy {len(new_safe_for_player)} ô chắc chắn an toàn"
                + (f" và {len(new_mines_for_player)} ô chắc chắn có mìn." if new_mines_for_player else ".")
            )
            c_flags = []
        elif new_mines_for_player:
            status = SolverStatus.MINES_FOUND
            summary = f"Xác định chắc chắn {len(new_mines_for_player)} ô có mìn."
            c_flags = []
        elif search_limit_reached:
            status = SolverStatus.SEARCH_LIMIT_REACHED
            summary = (
                f"Đạt giới hạn tìm kiếm (states={states_explored}/{cfg.max_states}, "
                f"timeout={cfg.timeout_seconds}s); không kết luận vô nghiệm."
            )
            c_flags = []
        elif cfg.report_probability_available and probability_feasible_ready and unresolved_cells:
            status = SolverStatus.PROBABILITY_AVAILABLE
            summary = "Không có nước đi chắc chắn thuần logic; khả năng tính phân phối xác suất khả dụng."
            c_flags = []
        else:
            status = SolverStatus.LOGIC_STUCK
            summary = "Chưa thể suy luận thêm ô chắc chắn bằng các quy tắc logic hiện tại."
            c_flags = []

        return cls._build_final_result(
            status=status,
            width=width,
            height=height,
            mine_count=mine_count,
            revealed=revealed,
            deduced_safe=new_safe_for_player,
            deduced_mines=new_mines_for_player,
            assumed_flag_mines=assumed_flag_mines,
            steps=steps,
            techniques_used=techniques_used,
            warnings=warnings,
            trust_flags=cfg.trust_player_flags,
            states_explored=states_explored,
            search_limit_reached=search_limit_reached,
            elapsed_ms=int((time.monotonic() - t0) * 1000),
            explanation=summary,
            contradiction_flags=c_flags,
            probability_ready=probability_feasible_ready,
        )

    @classmethod
    def _solve_components_backtracking(
        cls,
        *,
        constraints: list[_Constraint],
        all_unknown_cells: list[tuple[int, int]],
        remaining_mines: int,
        cfg: SolverConfig,
        deadline: float,
        current_states: int,
    ) -> dict[str, Any]:
        """Decompose frontier into connected components and run pruned bounded backtracking."""
        # Build connected components over frontier constraints + variables
        var_to_eqs: dict[tuple[int, int], list[int]] = {}
        for idx, eq in enumerate(constraints):
            for v in eq.variables:
                var_to_eqs.setdefault(v, []).append(idx)

        visited_vars: set[tuple[int, int]] = set()
        components: list[tuple[list[tuple[int, int]], list[_Constraint]]] = []

        for v in sorted(var_to_eqs.keys()):
            if v in visited_vars:
                continue
            comp_vars: set[tuple[int, int]] = set()
            comp_eq_idxs: set[int] = set()
            queue: deque[tuple[int, int]] = deque([v])
            visited_vars.add(v)
            while queue:
                cur = queue.popleft()
                comp_vars.add(cur)
                for eq_idx in var_to_eqs[cur]:
                    if eq_idx not in comp_eq_idxs:
                        comp_eq_idxs.add(eq_idx)
                        for nxt in constraints[eq_idx].variables:
                            if nxt not in visited_vars:
                                visited_vars.add(nxt)
                                queue.append(nxt)
            components.append(
                (sorted(comp_vars), [constraints[i] for i in sorted(comp_eq_idxs)])
            )

        frontier_var_count = sum(len(cv) for cv, _ in components)
        non_frontier = [cell for cell in all_unknown_cells if cell not in visited_vars]
        non_frontier_count = len(non_frontier)
        _ = frontier_var_count

        states_explored = current_states
        limit_hit = False
        forced_safe: set[tuple[int, int]] = set()
        forced_mines: set[tuple[int, int]] = set()
        comp_summaries: list[dict[str, Any]] = []
        complete_results: list[tuple[list[tuple[int, int]], list[_Constraint], dict[int, int], dict[int, list[int]], int]] = []

        # Enumerate valid mine patterns per component independently
        for comp_vars, comp_eqs in components:
            n_vars = len(comp_vars)
            if n_vars > cfg.max_component_vars or states_explored >= cfg.max_states or time.monotonic() > deadline:
                limit_hit = True
                continue

            var_index = {pos: i for i, pos in enumerate(comp_vars)}
            # Sort variables by number of constraints touching them (tightest first)
            order = sorted(
                range(n_vars),
                key=lambda idx: (-len(var_to_eqs[comp_vars[idx]]), comp_vars[idx]),
            )
            pos_in_order = {var_idx: step_idx for step_idx, var_idx in enumerate(order)}

            eq_specs: list[tuple[list[int], int]] = [
                ([var_index[p] for p in eq.variables], eq.needed_mines)
                for eq in comp_eqs
            ]
            # Map each order position to equations touching that variable
            var_touching_eqs: list[list[int]] = [[] for _ in range(n_vars)]
            for eq_i, (idxs, _) in enumerate(eq_specs):
                for vi in idxs:
                    var_touching_eqs[vi].append(eq_i)

            assignment = [-1] * n_vars
            eq_assigned_mines = [0] * len(eq_specs)
            eq_unassigned = [len(idxs) for idxs, _ in eq_specs]
            # Track per-mine-count validity & cell hit counts: counts_by_k[k] = total configs, hits_by_k[k][vi] = mine hits
            counts_by_k: dict[int, int] = {}
            hits_by_k: dict[int, list[int]] = {}
            comp_aborted = False

            def backtrack(step_idx: int, mines_so_far: int) -> None:
                nonlocal states_explored, limit_hit, comp_aborted
                if comp_aborted:
                    return
                if states_explored >= cfg.max_states or time.monotonic() > deadline:
                    limit_hit = True
                    comp_aborted = True
                    return
                states_explored += 1

                if mines_so_far > remaining_mines:
                    return

                if step_idx == n_vars:
                    counts_by_k[mines_so_far] = counts_by_k.get(mines_so_far, 0) + 1
                    hit_vec = hits_by_k.get(mines_so_far)
                    if hit_vec is None:
                        hit_vec = [0] * n_vars
                        hits_by_k[mines_so_far] = hit_vec
                    for vi, val in enumerate(assignment):
                        if val == 1:
                            hit_vec[vi] += 1
                    return

                vi = order[step_idx]
                touching = var_touching_eqs[vi]
                for choice in (0, 1):
                    # Apply & check local equation bounds immediately
                    feasible = True
                    assignment[vi] = choice
                    for eq_i in touching:
                        eq_unassigned[eq_i] -= 1
                        eq_assigned_mines[eq_i] += choice
                        target = eq_specs[eq_i][1]
                        if (
                            eq_assigned_mines[eq_i] > target
                            or eq_assigned_mines[eq_i] + eq_unassigned[eq_i] < target
                        ):
                            feasible = False
                    if feasible:
                        backtrack(step_idx + 1, mines_so_far + choice)
                    for eq_i in touching:
                        eq_assigned_mines[eq_i] -= choice
                        eq_unassigned[eq_i] += 1
                    assignment[vi] = -1

            _ = pos_in_order
            backtrack(0, 0)

            if comp_aborted:
                continue

            if not counts_by_k:
                return {
                    "contradiction": True,
                    "contradictionMessage": (
                        "Backtracking theo từng thành phần liên thông cho thấy không tồn tại "
                        f"cấu hình mìn hợp lệ cho vùng biên gồm {n_vars} ô."
                    ),
                    "refs": [eq.to_ref() for eq in comp_eqs[:4]],
                    "statesExplored": states_explored,
                    "searchLimitReached": limit_hit,
                    "forcedSafe": [],
                    "forcedMines": [],
                    "allComponentsComplete": False,
                }

            complete_results.append((comp_vars, comp_eqs, counts_by_k, hits_by_k, n_vars))

        all_components_complete = (not limit_hit) and (len(complete_results) == len(components))

        # Apply exact per-component & global remaining-mine filtering
        total_min_mines_all = sum(min(r[2].keys()) for r in complete_results) if complete_results else 0
        total_max_mines_all = sum(max(r[2].keys()) for r in complete_results) if complete_results else 0

        if all_components_complete:
            # Check global remaining mine budget consistency across all components + non-frontier
            if remaining_mines < total_min_mines_all or remaining_mines > total_max_mines_all + non_frontier_count:
                return {
                    "contradiction": True,
                    "contradictionMessage": (
                        f"Mâu thuẫn tổng số mìn còn lại ({remaining_mines}): các vùng biên cần ít nhất "
                        f"{total_min_mines_all} mìn và tối đa {total_max_mines_all + non_frontier_count} mìn."
                    ),
                    "refs": [{"remainingMines": remaining_mines, "minRequired": total_min_mines_all}],
                    "statesExplored": states_explored,
                    "searchLimitReached": limit_hit,
                    "forcedSafe": [],
                    "forcedMines": [],
                    "allComponentsComplete": False,
                }

            # Global exact feasible mine counts for non-frontier & per-component filtering
            if remaining_mines == total_max_mines_all + non_frontier_count and non_frontier_count > 0:
                forced_mines.update(non_frontier)
                comp_summaries.append({"nonFrontierMines": len(non_frontier)})
            elif remaining_mines == total_min_mines_all and non_frontier_count > 0:
                forced_safe.update(non_frontier)
                comp_summaries.append({"nonFrontierSafe": len(non_frontier)})

        for comp_vars, comp_eqs, counts_by_k, hits_by_k, n_vars in complete_results:
            if all_components_complete:
                other_min = total_min_mines_all - min(counts_by_k.keys())
                other_max = total_max_mines_all - max(counts_by_k.keys())
                k_min = remaining_mines - other_max - non_frontier_count
                k_max = remaining_mines - other_min
                valid_ks = [k for k in counts_by_k if k_min <= k <= k_max]
            else:
                valid_ks = list(counts_by_k.keys())

            if not valid_ks:
                return {
                    "contradiction": True,
                    "contradictionMessage": (
                        "Không còn cấu hình thành phần nào thỏa mãn tổng số mìn còn lại trên toàn bảng."
                    ),
                    "refs": [eq.to_ref() for eq in comp_eqs[:4]],
                    "statesExplored": states_explored,
                    "searchLimitReached": limit_hit,
                    "forcedSafe": [],
                    "forcedMines": [],
                    "allComponentsComplete": False,
                }

            total_configs = sum(counts_by_k[k] for k in valid_ks)
            local_safe = []
            local_mines = []
            for vi, pos in enumerate(comp_vars):
                mine_sum = sum(hits_by_k[k][vi] for k in valid_ks)
                if mine_sum == 0:
                    forced_safe.add(pos)
                    local_safe.append(pos)
                elif mine_sum == total_configs:
                    forced_mines.add(pos)
                    local_mines.append(pos)
            if local_safe or local_mines:
                comp_summaries.append(
                    {
                        "componentVariables": n_vars,
                        "validConfigurations": total_configs,
                        "forcedSafe": _sorted_coords(local_safe),
                        "forcedMines": _sorted_coords(local_mines),
                    }
                )

        explanation = (
            f"Phân rã thành {len(components)} thành phần độc lập & Backtracking có giới hạn "
            f"(đã duyệt {states_explored} trạng thái): tìm thấy {len(forced_safe)} ô 100% an toàn "
            f"và {len(forced_mines)} ô 100% có mìn trong mọi cấu hình hợp lệ."
        )
        return {
            "contradiction": False,
            "contradictionMessage": "",
            "statesExplored": states_explored,
            "searchLimitReached": limit_hit,
            "forcedSafe": sorted(forced_safe),
            "forcedMines": sorted(forced_mines),
            "explanation": explanation,
            "refs": comp_summaries,
            "allComponentsComplete": all_components_complete,
        }

    @classmethod
    def _error_response(
        cls,
        *,
        status: SolverStatus,
        message: str,
        trust_flags: bool,
        elapsed_ms: int,
    ) -> dict[str, Any]:
        return {
            "status": status.value,
            "message": message,
            "safeCells": [],
            "mineCells": [],
            "assumedFlagMines": [],
            "contradictionFlags": [],
            "techniquesUsed": [],
            "steps": [],
            "warnings": [cls.TRUST_WARNING] if trust_flags else [],
            "trustPlayerFlags": trust_flags,
            "statesExplored": 0,
            "searchLimitReached": False,
            "probabilityAvailable": False,
            "elapsedMs": elapsed_ms,
        }

    @classmethod
    def _build_final_result(
        cls,
        *,
        status: SolverStatus,
        width: int,
        height: int,
        mine_count: int,
        revealed: dict[tuple[int, int], int],
        deduced_safe: Iterable[tuple[int, int]],
        deduced_mines: Iterable[tuple[int, int]],
        assumed_flag_mines: Iterable[tuple[int, int]],
        steps: list[SolutionStep],
        techniques_used: list[str],
        warnings: list[str],
        trust_flags: bool,
        states_explored: int,
        search_limit_reached: bool,
        elapsed_ms: int,
        explanation: str,
        contradiction_flags: list[list[int]],
        probability_ready: bool = False,
    ) -> dict[str, Any]:
        return {
            "status": status.value,
            "message": explanation,
            "boardWidth": width,
            "boardHeight": height,
            "mineCount": mine_count,
            "revealedCount": len(revealed),
            "safeCells": _sorted_coords(deduced_safe),
            "mineCells": _sorted_coords(deduced_mines),
            "assumedFlagMines": _sorted_coords(assumed_flag_mines),
            "contradictionFlags": contradiction_flags,
            "techniquesUsed": list(techniques_used),
            "steps": [s.to_dict() for s in steps],
            "warnings": list(warnings),
            "trustPlayerFlags": trust_flags,
            "statesExplored": states_explored,
            "searchLimitReached": search_limit_reached,
            "probabilityAvailable": probability_ready,
            "elapsedMs": elapsed_ms,
        }
