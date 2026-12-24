"""SudokuSolver: logic-first CSP solver + MRV Backtracking for 4×4, 9×9, and 16×16."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Sequence

from .board_config import BoardConfig
from .sudoku_board import BoardValidationError, SudokuBoard
from .sudoku_validator import SudokuValidationError, SudokuValidator


@dataclass
class SolutionStep:
    """One recorded deduction or search step inside SolutionPlayer."""

    step_number: int
    technique: str
    affected_cells: list[dict[str, int]]
    explanation: str
    candidate_changes: list[dict[str, Any]] = field(default_factory=list)
    value_changes: list[dict[str, Any]] = field(default_factory=list)
    is_guess: bool = False
    is_contradiction: bool = False
    board_state_after_step: list[list[str | None]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "stepNumber": self.step_number,
            "technique": self.technique,
            "affectedCells": self.affected_cells,
            "explanation": self.explanation,
            "candidateChanges": self.candidate_changes,
            "valueChanges": self.value_changes,
            "isGuess": self.is_guess,
            "isContradiction": self.is_contradiction,
            "boardStateAfterStep": self.board_state_after_step,
        }


@dataclass
class SolverResult:
    """Structured result emitted by SudokuSolver.solve()."""

    status: str  # INVALID_INPUT | NO_SOLUTION | UNIQUE_SOLUTION | MULTIPLE_SOLUTIONS | SEARCH_LIMIT_REACHED
    solutions_count: int
    solutions: list[list[list[str]]]
    states_explored: int
    elapsed_ms: float
    limit_hit: str | None = None
    steps: list[SolutionStep] = field(default_factory=list)
    required_techniques: list[str] = field(default_factory=list)
    used_backtracking: bool = False
    message: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "solutionsCount": self.solutions_count,
            "solutions": self.solutions,
            "statesExplored": self.states_explored,
            "elapsedMs": round(self.elapsed_ms, 3),
            "limitHit": self.limit_hit,
            "steps": [s.to_dict() for s in self.steps],
            "requiredTechniques": self.required_techniques,
            "usedBacktracking": self.used_backtracking,
            "message": self.message,
        }


class SudokuSolver:
    """Size-agnostic bitmask CSP Sudoku solver prioritizing human-style logic before MRV search."""

    TECHNIQUE_ORDER = (
        "NAKED_SINGLE",
        "HIDDEN_SINGLE",
        "NAKED_PAIR",
        "HIDDEN_PAIR",
        "POINTING_PAIR",
        "BOX_LINE_REDUCTION",
        "X_WING",
        "BACKTRACKING_GUESS",
    )

    @staticmethod
    def _mask_to_syms(mask: int, symbols: tuple[str, ...]) -> list[str]:
        return [symbols[i] for i in range(len(symbols)) if (mask >> i) & 1]

    @staticmethod
    def _build_units(config: BoardConfig) -> tuple[
        list[list[tuple[int, int]]],
        list[list[tuple[int, int]]],
        list[list[tuple[int, int]]],
        list[tuple[str, list[tuple[int, int]]]],
        list[list[list[tuple[int, int]]]],
    ]:
        n = config.size
        br, bc = config.box_rows, config.box_columns
        rows = [[(r, c) for c in range(n)] for r in range(n)]
        cols = [[(r, c) for r in range(n)] for c in range(n)]
        boxes: list[list[tuple[int, int]]] = []
        for b_r in range(n // br):
            for b_c in range(n // bc):
                boxes.append([
                    (r, c)
                    for r in range(b_r * br, (b_r + 1) * br)
                    for c in range(b_c * bc, (b_c + 1) * bc)
                ])

        all_units: list[tuple[str, list[tuple[int, int]]]] = []
        for r, coords in enumerate(rows):
            all_units.append((f"Hàng {r + 1}", coords))
        for c, coords in enumerate(cols):
            all_units.append((f"Cột {c + 1}", coords))
        for idx, coords in enumerate(boxes):
            all_units.append((f"Khối {idx + 1}", coords))

        peers: list[list[list[tuple[int, int]]]] = [[[] for _ in range(n)] for _ in range(n)]
        for r in range(n):
            for c in range(n):
                box_idx = (r // br) * (n // bc) + (c // bc)
                seen = {(r, c)}
                p_list: list[tuple[int, int]] = []
                for unit in (rows[r], cols[c], boxes[box_idx]):
                    for pos in unit:
                        if pos not in seen:
                            seen.add(pos)
                            p_list.append(pos)
                peers[r][c] = p_list

        return rows, cols, boxes, all_units, peers

    @classmethod
    def solve(
        cls,
        *,
        config: BoardConfig | None = None,
        size: int | None = None,
        grid: Sequence[Sequence[Any]] | None = None,
        board: SudokuBoard | None = None,
        max_states: int = 50_000,
        timeout_seconds: float = 5.0,
        max_solutions: int = 2,
        record_steps: bool = True,
        compat: bool = True,
        allow_backtracking: bool = True,
    ) -> SolverResult:
        t_start = time.perf_counter()

        try:
            if board is not None:
                work_board = board.clone()
                cfg = work_board.config
            else:
                if grid is None:
                    return SolverResult(
                        status="INVALID_INPUT",
                        solutions_count=0,
                        solutions=[],
                        states_explored=0,
                        elapsed_ms=(time.perf_counter() - t_start) * 1000.0,
                        message="Thiếu dữ liệu lưới Sudoku đầu vào.",
                    )
                if config is not None:
                    cfg = config
                else:
                    inferred = size if size is not None else len(grid)
                    cfg = BoardConfig.for_size(inferred)
                work_board = SudokuBoard(config=cfg, grid=grid, compat=compat)
        except (ValueError, BoardValidationError, SudokuValidationError) as exc:
            return SolverResult(
                status="INVALID_INPUT",
                solutions_count=0,
                solutions=[],
                states_explored=0,
                elapsed_ms=(time.perf_counter() - t_start) * 1000.0,
                message=str(exc),
            )

        check = SudokuValidator.validate_board(work_board)
        if not check["valid"]:
            return SolverResult(
                status="INVALID_INPUT",
                solutions_count=0,
                solutions=[],
                states_explored=0,
                elapsed_ms=(time.perf_counter() - t_start) * 1000.0,
                message=check["errors"][0]["message"] if check["errors"] else "Bảng đầu vào có xung đột.",
            )

        n = cfg.size
        syms = cfg.symbols
        sym_to_idx = {s: i for i, s in enumerate(syms)}
        full_mask = (1 << n) - 1
        rows, cols, boxes, all_units, peers = cls._build_units(cfg)

        # Build initial value array (-1 = None, else 0..n-1) & bitmask candidates
        vals: list[list[int]] = [
            [-1 if work_board.cells[r][c].value is None else sym_to_idx[work_board.cells[r][c].value] for c in range(n)]
            for r in range(n)
        ]
        cands: list[list[int]] = [[0 for _ in range(n)] for _ in range(n)]
        for r in range(n):
            for c in range(n):
                if vals[r][c] != -1:
                    cands[r][c] = 0
                    continue
                used = 0
                for pr, pc in peers[r][c]:
                    if vals[pr][pc] != -1:
                        used |= (1 << vals[pr][pc])
                cands[r][c] = full_mask & ~used
                if cands[r][c] == 0:
                    return SolverResult(
                        status="NO_SOLUTION",
                        solutions_count=0,
                        solutions=[],
                        states_explored=1,
                        elapsed_ms=(time.perf_counter() - t_start) * 1000.0,
                        message=f"Ô ({r + 1}, {c + 1}) không còn ứng viên hợp lệ.",
                    )

        steps: list[SolutionStep] = []
        used_techniques: list[str] = []
        used_backtracking = False

        def note_tech(tech: str) -> None:
            if tech not in used_techniques:
                used_techniques.append(tech)

        def snapshot_board(cur_vals: list[list[int]]) -> list[list[str | None]]:
            return [[None if v == -1 else syms[v] for v in row] for row in cur_vals]

        def add_step(
            *,
            cur_vals: list[list[int]],
            technique: str,
            affected: list[tuple[int, int]],
            explanation: str,
            cand_changes: list[dict[str, Any]] | None = None,
            val_changes: list[dict[str, Any]] | None = None,
            is_guess: bool = False,
            is_contradiction: bool = False,
        ) -> None:
            if not record_steps or len(steps) >= 1500:
                return
            steps.append(
                SolutionStep(
                    step_number=len(steps) + 1,
                    technique=technique,
                    affected_cells=[{"r": r, "c": c} for r, c in affected],
                    explanation=explanation,
                    candidate_changes=cand_changes or [],
                    value_changes=val_changes or [],
                    is_guess=is_guess,
                    is_contradiction=is_contradiction,
                    board_state_after_step=snapshot_board(cur_vals),
                )
            )

        def assign_val(
            cur_vals: list[list[int]],
            cur_cands: list[list[int]],
            r: int,
            c: int,
            s_idx: int,
            *,
            collect_changes: bool = False,
        ) -> tuple[bool, list[dict[str, Any]]]:
            changes: list[dict[str, Any]] = []
            bit = 1 << s_idx
            if not (cur_cands[r][c] & bit):
                return False, changes
            if collect_changes:
                before = cls._mask_to_syms(cur_cands[r][c], syms)
                changes.append({"r": r, "c": c, "before": before, "after": [syms[s_idx]]})
            cur_vals[r][c] = s_idx
            cur_cands[r][c] = 0
            for pr, pc in peers[r][c]:
                if cur_vals[pr][pc] == -1 and (cur_cands[pr][pc] & bit):
                    if collect_changes:
                        before_p = cls._mask_to_syms(cur_cands[pr][pc], syms)
                    cur_cands[pr][pc] &= ~bit
                    if collect_changes:
                        after_p = cls._mask_to_syms(cur_cands[pr][pc], syms)
                        changes.append({"r": pr, "c": pc, "before": before_p, "after": after_p})
                    if cur_cands[pr][pc] == 0:
                        return False, changes
                elif cur_vals[pr][pc] == s_idx:
                    return False, changes
            return True, changes

        def propagate_logic(
            cur_vals: list[list[int]],
            cur_cands: list[list[int]],
            *,
            trace_steps: bool,
            is_inside_guess: bool = False,
        ) -> tuple[bool, str | None]:
            while True:
                if (time.perf_counter() - t_start) >= timeout_seconds:
                    return False, "TIMEOUT"

                # Quick contradiction check
                for r in range(n):
                    for c in range(n):
                        if cur_vals[r][c] == -1 and cur_cands[r][c] == 0:
                            return False, f"Ô ({r + 1}, {c + 1}) hết ứng viên hợp lệ."

                # 1. Naked Single
                found_naked = None
                for r in range(n):
                    for c in range(n):
                        if cur_vals[r][c] == -1 and cur_cands[r][c].bit_count() == 1:
                            found_naked = (r, c, cur_cands[r][c].bit_length() - 1)
                            break
                    if found_naked is not None:
                        break
                if found_naked is not None:
                    r, c, s_idx = found_naked
                    if not is_inside_guess:
                        note_tech("NAKED_SINGLE")
                    ok, ch = assign_val(cur_vals, cur_cands, r, c, s_idx, collect_changes=trace_steps)
                    if not ok:
                        return False, f"Mâu thuẫn khi điền '{syms[s_idx]}' vào ({r + 1}, {c + 1})."
                    add_step(
                        cur_vals=cur_vals,
                        technique="NAKED_SINGLE",
                        affected=[(r, c)],
                        explanation=f"Ô ({r + 1}, {c + 1}) chỉ còn duy nhất 1 ứng viên là '{syms[s_idx]}'.",
                        cand_changes=ch,
                        val_changes=[{"r": r, "c": c, "before": None, "after": syms[s_idx]}],
                        is_guess=is_inside_guess,
                    )
                    continue

                # 2. Hidden Single
                found_hidden = None
                for unit_name, unit in all_units:
                    for s_idx in range(n):
                        bit = 1 << s_idx
                        places: list[tuple[int, int]] = []
                        already = False
                        for ur, uc in unit:
                            if cur_vals[ur][uc] == s_idx:
                                already = True
                                break
                            if cur_vals[ur][uc] == -1 and (cur_cands[ur][uc] & bit):
                                places.append((ur, uc))
                        if already:
                            continue
                        if not places:
                            return False, f"{unit_name} không còn vị trí nào cho ký hiệu '{syms[s_idx]}'."
                        if len(places) == 1:
                            found_hidden = (unit_name, places[0][0], places[0][1], s_idx)
                            break
                    if found_hidden is not None:
                        break
                if found_hidden is not None:
                    unit_name, r, c, s_idx = found_hidden
                    if not is_inside_guess:
                        note_tech("HIDDEN_SINGLE")
                    ok, ch = assign_val(cur_vals, cur_cands, r, c, s_idx, collect_changes=trace_steps)
                    if not ok:
                        return False, f"Mâu thuẫn Hidden Single '{syms[s_idx]}' tại ({r + 1}, {c + 1})."
                    add_step(
                        cur_vals=cur_vals,
                        technique="HIDDEN_SINGLE",
                        affected=[(r, c)],
                        explanation=(
                            f"Trong {unit_name}, chỉ còn ô ({r + 1}, {c + 1}) chứa được '{syms[s_idx]}'."
                        ),
                        cand_changes=ch,
                        val_changes=[{"r": r, "c": c, "before": None, "after": syms[s_idx]}],
                        is_guess=is_inside_guess,
                    )
                    continue

                # 3. Naked Pair
                progressed = False
                for unit_name, unit in all_units:
                    pair_buckets: dict[int, list[tuple[int, int]]] = {}
                    for ur, uc in unit:
                        if cur_vals[ur][uc] == -1 and cur_cands[ur][uc].bit_count() == 2:
                            pair_buckets.setdefault(cur_cands[ur][uc], []).append((ur, uc))
                    for mask, pair_cells in pair_buckets.items():
                        if len(pair_cells) == 2:
                            ch: list[dict[str, Any]] = []
                            elim_cells: list[tuple[int, int]] = []
                            for ur, uc in unit:
                                if cur_vals[ur][uc] == -1 and (ur, uc) not in pair_cells:
                                    if cur_cands[ur][uc] & mask:
                                        before = cls._mask_to_syms(cur_cands[ur][uc], syms) if trace_steps else []
                                        cur_cands[ur][uc] &= ~mask
                                        elim_cells.append((ur, uc))
                                        if trace_steps:
                                            ch.append({
                                                "r": ur,
                                                "c": uc,
                                                "before": before,
                                                "after": cls._mask_to_syms(cur_cands[ur][uc], syms),
                                            })
                                        if cur_cands[ur][uc] == 0:
                                            return False, f"Ô ({ur + 1}, {uc + 1}) hết ứng viên sau Naked Pair."
                            if elim_cells:
                                if not is_inside_guess:
                                    note_tech("NAKED_PAIR")
                                p_syms = ", ".join(cls._mask_to_syms(mask, syms))
                                add_step(
                                    cur_vals=cur_vals,
                                    technique="NAKED_PAIR",
                                    affected=pair_cells + elim_cells,
                                    explanation=(
                                        f"Cặp {{{p_syms}}} trong {unit_name} loại bỏ các ứng viên này khỏi {len(elim_cells)} ô khác."
                                    ),
                                    cand_changes=ch,
                                    is_guess=is_inside_guess,
                                )
                                progressed = True
                                break
                    if progressed:
                        break
                if progressed:
                    continue

                # 4. Hidden Pair
                for unit_name, unit in all_units:
                    sym_positions: dict[int, list[tuple[int, int]]] = {}
                    for s_idx in range(n):
                        bit = 1 << s_idx
                        pos = [(ur, uc) for ur, uc in unit if cur_vals[ur][uc] == -1 and (cur_cands[ur][uc] & bit)]
                        if len(pos) == 2:
                            sym_positions[s_idx] = pos
                    by_pair: dict[tuple[tuple[int, int], tuple[int, int]], list[int]] = {}
                    for s_idx, pos in sym_positions.items():
                        key = (pos[0], pos[1])
                        by_pair.setdefault(key, []).append(s_idx)
                    for (p1, p2), s_list in by_pair.items():
                        if len(s_list) == 2:
                            pair_mask = (1 << s_list[0]) | (1 << s_list[1])
                            if (cur_cands[p1[0]][p1[1]] & ~pair_mask) or (cur_cands[p2[0]][p2[1]] & ~pair_mask):
                                ch = []
                                for pr, pc in (p1, p2):
                                    if cur_cands[pr][pc] & ~pair_mask:
                                        before = cls._mask_to_syms(cur_cands[pr][pc], syms) if trace_steps else []
                                        cur_cands[pr][pc] &= pair_mask
                                        if trace_steps:
                                            ch.append({
                                                "r": pr,
                                                "c": pc,
                                                "before": before,
                                                "after": cls._mask_to_syms(cur_cands[pr][pc], syms),
                                            })
                                if not is_inside_guess:
                                    note_tech("HIDDEN_PAIR")
                                p_syms = f"{syms[s_list[0]]}, {syms[s_list[1]]}"
                                add_step(
                                    cur_vals=cur_vals,
                                    technique="HIDDEN_PAIR",
                                    affected=[p1, p2],
                                    explanation=f"Hidden Pair {{{p_syms}}} trong {unit_name} giữ lại đúng 2 ứng viên tại 2 ô khóa.",
                                    cand_changes=ch,
                                    is_guess=is_inside_guess,
                                )
                                progressed = True
                                break
                    if progressed:
                        break
                if progressed:
                    continue

                # 5. Pointing Pair / Line (Box -> Row/Col)
                for b_idx, box_cells in enumerate(boxes):
                    box_set = set(box_cells)
                    for s_idx in range(n):
                        bit = 1 << s_idx
                        pos = [(ur, uc) for ur, uc in box_cells if cur_vals[ur][uc] == -1 and (cur_cands[ur][uc] & bit)]
                        if len(pos) < 2:
                            continue
                        row_set = {ur for ur, _ in pos}
                        col_set = {uc for _, uc in pos}
                        elim_targets: list[tuple[int, int]] = []
                        line_label = ""
                        if len(row_set) == 1:
                            target_r = next(iter(row_set))
                            elim_targets = [
                                (ur, uc)
                                for ur, uc in rows[target_r]
                                if (ur, uc) not in box_set and cur_vals[ur][uc] == -1 and (cur_cands[ur][uc] & bit)
                            ]
                            line_label = f"Hàng {target_r + 1}"
                        elif len(col_set) == 1:
                            target_c = next(iter(col_set))
                            elim_targets = [
                                (ur, uc)
                                for ur, uc in cols[target_c]
                                if (ur, uc) not in box_set and cur_vals[ur][uc] == -1 and (cur_cands[ur][uc] & bit)
                            ]
                            line_label = f"Cột {target_c + 1}"
                        if elim_targets:
                            ch = []
                            for er, ec in elim_targets:
                                before = cls._mask_to_syms(cur_cands[er][ec], syms) if trace_steps else []
                                cur_cands[er][ec] &= ~bit
                                if trace_steps:
                                    ch.append({
                                        "r": er,
                                        "c": ec,
                                        "before": before,
                                        "after": cls._mask_to_syms(cur_cands[er][ec], syms),
                                    })
                                if cur_cands[er][ec] == 0:
                                    return False, f"Ô ({er + 1}, {ec + 1}) hết ứng viên sau Pointing Pair."
                            if not is_inside_guess:
                                note_tech("POINTING_PAIR")
                            add_step(
                                cur_vals=cur_vals,
                                technique="POINTING_PAIR",
                                affected=pos + elim_targets,
                                explanation=(
                                    f"Ứng viên '{syms[s_idx]}' trong Khối {b_idx + 1} chỉ nằm trên {line_label}, loại bỏ khỏi phần còn lại của {line_label}."
                                ),
                                cand_changes=ch,
                                is_guess=is_inside_guess,
                            )
                            progressed = True
                            break
                    if progressed:
                        break
                if progressed:
                    continue

                # 6. Box-Line Reduction (Row/Col -> Box)
                for is_row, line_units in ((True, rows), (False, cols)):
                    for idx, line_cells in enumerate(line_units):
                        line_set = set(line_cells)
                        for s_idx in range(n):
                            bit = 1 << s_idx
                            pos = [(ur, uc) for ur, uc in line_cells if cur_vals[ur][uc] == -1 and (cur_cands[ur][uc] & bit)]
                            if len(pos) < 2:
                                continue
                            box_coords = {
                                (ur // cfg.box_rows) * (n // cfg.box_columns) + (uc // cfg.box_columns)
                                for ur, uc in pos
                            }
                            if len(box_coords) == 1:
                                b_idx = next(iter(box_coords))
                                elim_targets = [
                                    (ur, uc)
                                    for ur, uc in boxes[b_idx]
                                    if (ur, uc) not in line_set and cur_vals[ur][uc] == -1 and (cur_cands[ur][uc] & bit)
                                ]
                                if elim_targets:
                                    ch = []
                                    for er, ec in elim_targets:
                                        before = cls._mask_to_syms(cur_cands[er][ec], syms) if trace_steps else []
                                        cur_cands[er][ec] &= ~bit
                                        if trace_steps:
                                            ch.append({
                                                "r": er,
                                                "c": ec,
                                                "before": before,
                                                "after": cls._mask_to_syms(cur_cands[er][ec], syms),
                                            })
                                        if cur_cands[er][ec] == 0:
                                            return False, f"Ô ({er + 1}, {ec + 1}) hết ứng viên sau Box-Line Reduction."
                                    if not is_inside_guess:
                                        note_tech("BOX_LINE_REDUCTION")
                                    label = f"{'Hàng' if is_row else 'Cột'} {idx + 1}"
                                    add_step(
                                        cur_vals=cur_vals,
                                        technique="BOX_LINE_REDUCTION",
                                        affected=pos + elim_targets,
                                        explanation=(
                                            f"Ứng viên '{syms[s_idx]}' trên {label} chỉ nằm trong Khối {b_idx + 1}, loại bỏ khỏi các ô khác trong khối."
                                        ),
                                        cand_changes=ch,
                                        is_guess=is_inside_guess,
                                    )
                                    progressed = True
                                    break
                        if progressed:
                            break
                    if progressed:
                        break
                if progressed:
                    continue

                # 7. X-Wing (Rows -> Cols and Cols -> Rows)
                for axis_row in (True, False):
                    for s_idx in range(n):
                        bit = 1 << s_idx
                        pair_lines: dict[tuple[int, int], list[int]] = {}
                        for primary in range(n):
                            secondaries = [
                                sec
                                for sec in range(n)
                                if (
                                    (cur_vals[primary][sec] == -1 and (cur_cands[primary][sec] & bit))
                                    if axis_row
                                    else (cur_vals[sec][primary] == -1 and (cur_cands[sec][primary] & bit))
                                )
                            ]
                            if len(secondaries) == 2:
                                pair_lines.setdefault((secondaries[0], secondaries[1]), []).append(primary)
                        for (sec1, sec2), prim_list in pair_lines.items():
                            if len(prim_list) == 2:
                                p1, p2 = prim_list
                                elim_targets = []
                                for other_p in range(n):
                                    if other_p in (p1, p2):
                                        continue
                                    for sec in (sec1, sec2):
                                        er, ec = (other_p, sec) if axis_row else (sec, other_p)
                                        if cur_vals[er][ec] == -1 and (cur_cands[er][ec] & bit):
                                            elim_targets.append((er, ec))
                                if elim_targets:
                                    ch = []
                                    for er, ec in elim_targets:
                                        before = cls._mask_to_syms(cur_cands[er][ec], syms) if trace_steps else []
                                        cur_cands[er][ec] &= ~bit
                                        if trace_steps:
                                            ch.append({
                                                "r": er,
                                                "c": ec,
                                                "before": before,
                                                "after": cls._mask_to_syms(cur_cands[er][ec], syms),
                                            })
                                        if cur_cands[er][ec] == 0:
                                            return False, f"Ô ({er + 1}, {ec + 1}) hết ứng viên sau X-Wing."
                                    if not is_inside_guess:
                                        note_tech("X_WING")
                                    corners = (
                                        [(p1, sec1), (p1, sec2), (p2, sec1), (p2, sec2)]
                                        if axis_row
                                        else [(sec1, p1), (sec2, p1), (sec1, p2), (sec2, p2)]
                                    )
                                    add_step(
                                        cur_vals=cur_vals,
                                        technique="X_WING",
                                        affected=corners + elim_targets,
                                        explanation=(
                                            f"Kỹ thuật X-Wing cho '{syms[s_idx]}' loại bỏ ứng viên tại {len(elim_targets)} ô."
                                        ),
                                        cand_changes=ch,
                                        is_guess=is_inside_guess,
                                    )
                                    progressed = True
                                    break
                        if progressed:
                            break
                    if progressed:
                        break
                if progressed:
                    continue

                break
            return True, None

        solutions: list[list[list[str]]] = []
        solution_sigs: set[tuple[tuple[int, ...], ...]] = set()
        dead_states: set[tuple[tuple[int, ...], ...]] = set()
        states_explored = 0
        limit_hit: str | None = None
        first_sol_steps_frozen = False

        def is_solved(cur_vals: list[list[int]]) -> bool:
            return all(cur_vals[r][c] != -1 for r in range(n) for c in range(n))

        def pick_mrv_cell(cur_vals: list[list[int]], cur_cands: list[list[int]]) -> tuple[int, int] | None:
            best_cell = None
            best_cnt = n + 1
            for r in range(n):
                for c in range(n):
                    if cur_vals[r][c] == -1:
                        cnt = cur_cands[r][c].bit_count()
                        if cnt < best_cnt:
                            best_cnt = cnt
                            best_cell = (r, c)
                            if cnt <= 2:
                                return best_cell
            return best_cell

        def dfs(cur_vals: list[list[int]], cur_cands: list[list[int]], is_guess_branch: bool) -> None:
            nonlocal states_explored, limit_hit, used_backtracking, first_sol_steps_frozen

            if limit_hit is not None or len(solutions) >= max_solutions:
                return
            if (time.perf_counter() - t_start) >= timeout_seconds:
                limit_hit = "timeout_seconds"
                return
            if states_explored >= max_states:
                limit_hit = "max_states"
                return

            state_key = tuple(tuple(row) for row in cur_vals)
            if state_key in dead_states:
                return

            states_explored += 1
            ok, err_reason = propagate_logic(
                cur_vals,
                cur_cands,
                trace_steps=record_steps and not first_sol_steps_frozen,
                is_inside_guess=is_guess_branch,
            )
            if err_reason == "TIMEOUT":
                limit_hit = "timeout_seconds"
                return
            if not ok:
                if record_steps and not first_sol_steps_frozen and is_guess_branch:
                    add_step(
                        cur_vals=cur_vals,
                        technique="BACKTRACKING_CONTRADICTION",
                        affected=[],
                        explanation=f"Nhánh giả thiết gặp mâu thuẫn: {err_reason or 'không còn ứng viên'} — quay lui.",
                        is_guess=True,
                        is_contradiction=True,
                    )
                dead_states.add(state_key)
                return

            if is_solved(cur_vals):
                sol_sig = tuple(tuple(row) for row in cur_vals)
                if sol_sig not in solution_sigs:
                    solution_sigs.add(sol_sig)
                    solutions.append([[syms[v] for v in row] for row in cur_vals])
                    first_sol_steps_frozen = True
                return

            if not allow_backtracking:
                limit_hit = "backtracking_disabled"
                return

            mrv = pick_mrv_cell(cur_vals, cur_cands)
            if mrv is None:
                return
            mr, mc = mrv
            mask = cur_cands[mr][mc]
            if mask == 0:
                dead_states.add(state_key)
                return

            used_backtracking = True
            note_tech("BACKTRACKING_GUESS")

            for s_idx in range(n):
                if not ((mask >> s_idx) & 1):
                    continue
                if limit_hit is not None or len(solutions) >= max_solutions:
                    break
                next_vals = [row[:] for row in cur_vals]
                next_cands = [row[:] for row in cur_cands]
                trace_here = record_steps and not first_sol_steps_frozen
                before_syms = cls._mask_to_syms(next_cands[mr][mc], syms) if trace_here else []
                ok_assign, ch = assign_val(
                    next_vals, next_cands, mr, mc, s_idx, collect_changes=trace_here
                )
                if trace_here:
                    add_step(
                        cur_vals=next_vals,
                        technique="BACKTRACKING_GUESS",
                        affected=[(mr, mc)],
                        explanation=(
                            f"[Giả thiết] Ô ({mr + 1}, {mc + 1}) có {len(before_syms)} ứng viên "
                            f"({', '.join(before_syms)}); thử đặt '{syms[s_idx]}'."
                        ),
                        cand_changes=ch,
                        val_changes=[{"r": mr, "c": mc, "before": None, "after": syms[s_idx]}],
                        is_guess=True,
                    )
                before_sol_cnt = len(solutions)
                if ok_assign:
                    dfs(next_vals, next_cands, True)
                elif trace_here:
                    add_step(
                        cur_vals=next_vals,
                        technique="BACKTRACKING_CONTRADICTION",
                        affected=[(mr, mc)],
                        explanation=f"Thử '{syms[s_idx]}' tại ({mr + 1}, {mc + 1}) gây mâu thuẫn ngay lập tức — quay lui.",
                        is_guess=True,
                        is_contradiction=True,
                    )

                if trace_here and len(solutions) == before_sol_cnt and limit_hit is None:
                    add_step(
                        cur_vals=cur_vals,
                        technique="BACKTRACKING_RECOVERY",
                        affected=[(mr, mc)],
                        explanation=(
                            f"Khôi phục trạng thái trước giả thiết '{syms[s_idx]}' tại ({mr + 1}, {mc + 1})."
                        ),
                        val_changes=[{"r": mr, "c": mc, "before": syms[s_idx], "after": None}],
                        is_guess=True,
                        is_contradiction=False,
                    )

            if limit_hit is None and len(solutions) == 0:
                dead_states.add(state_key)

        dfs(vals, cands, False)
        elapsed_ms = (time.perf_counter() - t_start) * 1000.0

        if len(solutions) >= 2:
            status = "MULTIPLE_SOLUTIONS"
            msg = f"Đề có nhiều hơn 1 nghiệm (đã tìm thấy {len(solutions)} nghiệm)."
        elif limit_hit is not None:
            status = "SEARCH_LIMIT_REACHED"
            if len(solutions) == 1:
                msg = (
                    f"Tìm thấy 1 nghiệm nhưng chạm giới hạn {limit_hit} trước khi chứng minh tính duy nhất."
                )
            else:
                msg = f"Chạm giới hạn tài nguyên ({limit_hit}) trước khi hoàn tất tìm kiếm."
        elif len(solutions) == 1:
            status = "UNIQUE_SOLUTION"
            msg = "Đề có duy nhất 1 nghiệm hợp lệ."
        else:
            status = "NO_SOLUTION"
            msg = "Đề Sudoku vô nghiệm (không tồn tại lời giải thỏa mãn luật)."

        return SolverResult(
            status=status,
            solutions_count=len(solutions),
            solutions=solutions,
            states_explored=states_explored,
            elapsed_ms=elapsed_ms,
            limit_hit=limit_hit,
            steps=steps,
            required_techniques=used_techniques,
            used_backtracking=used_backtracking,
            message=msg,
        )

    @classmethod
    def solve_from_text(
        cls,
        text: str,
        *,
        size: int | None = None,
        config: BoardConfig | None = None,
        compat: bool = True,
        **kwargs: Any,
    ) -> SolverResult:
        t0 = time.perf_counter()
        try:
            parsed = SudokuValidator.parse_text_input(text, size=size, config=config, compat=compat)
        except SudokuValidationError as exc:
            return SolverResult(
                status="INVALID_INPUT",
                solutions_count=0,
                solutions=[],
                states_explored=0,
                elapsed_ms=(time.perf_counter() - t0) * 1000.0,
                message=str(exc),
            )
        return cls.solve(config=parsed["config"], grid=parsed["grid"], compat=False, **kwargs)

    @classmethod
    def solve_from_json(
        cls,
        raw_or_dict: str | dict[str, Any],
        *,
        compat: bool = True,
        **kwargs: Any,
    ) -> SolverResult:
        t0 = time.perf_counter()
        try:
            parsed = SudokuValidator.parse_json_input(raw_or_dict, compat=compat)
        except SudokuValidationError as exc:
            return SolverResult(
                status="INVALID_INPUT",
                solutions_count=0,
                solutions=[],
                states_explored=0,
                elapsed_ms=(time.perf_counter() - t0) * 1000.0,
                message=str(exc),
            )
        return cls.solve(config=parsed["config"], grid=parsed["grid"], compat=False, **kwargs)
