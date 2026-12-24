"""Phase 7 — HintManager (UI-, Auto-Apply-, and Ground-Truth-Independent).

Produces deterministic Logic Hints (via Phase 5 `MinesweeperSolver`) and lowest-risk
Probability Hints (via Phase 6 `ProbabilityAnalyzer`), strictly distinguishing guaranteed
deductions from probabilistic risk suggestions and never accessing `BoardModel` or `minePositions`.
"""

from __future__ import annotations

import hashlib
import json
from enum import Enum
from typing import Any, Iterable, Sequence

from .probability_analyzer import ProbabilityAnalyzer, ProbabilityConfig, ProbabilityStatus
from .solver import MinesweeperSolver, SolverConfig, SolverStatus


class HintType(str, Enum):
    SAFE_CELL = "SAFE_CELL"
    MINE_CELL = "MINE_CELL"
    LOGIC_EXPLANATION = "LOGIC_EXPLANATION"
    PROBABILITY_HINT = "PROBABILITY_HINT"
    NO_LOGIC_MOVE = "NO_LOGIC_MOVE"


DEFAULT_HINT_PENALTY = 5


def _build_signature(
    *,
    hint_type: HintType,
    suggested_cell: list[int] | None,
    revealed_cells: Sequence[Sequence[int]],
    flagged_cells: Sequence[Sequence[int]],
    trust_player_flags: bool,
) -> str:
    payload = {
        "hintType": hint_type.value,
        "suggestedCell": suggested_cell,
        "revealed": sorted([list(p) for p in revealed_cells]),
        "flags": sorted([list(p) for p in flagged_cells]) if trust_player_flags else [],
        "trustPlayerFlags": bool(trust_player_flags),
    }
    raw = json.dumps(payload, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


class HintManager:
    """Pure observable-state Hint advisor honoring `trustPlayerFlags` and no-Auto-Apply rules."""

    DEFAULT_PENALTY = DEFAULT_HINT_PENALTY

    @classmethod
    def generate_hint(
        cls,
        *,
        width: int,
        height: int,
        mine_count: int,
        adjacent_mine_counts: Sequence[Sequence[int | None]],
        revealed_cells: Iterable[Sequence[int]],
        flagged_cells: Iterable[Sequence[int]] | None = None,
        start_cell: Sequence[int] | None = None,
        first_click_mode: str = "SAFE_ZERO_REGION",
        trust_player_flags: bool = False,
        allow_probability: bool = True,
        preferred_type: HintType | str | None = None,
        max_states: int = 25_000,
        timeout_seconds: float = 1.5,
    ) -> dict[str, Any]:
        """Compute one structured Hint from observable state without modifying the board."""
        revealed_list = sorted([[int(p[0]), int(p[1])] for p in revealed_cells])
        flagged_list = sorted([[int(p[0]), int(p[1])] for p in (flagged_cells or [])])
        pref = (
            preferred_type
            if isinstance(preferred_type, HintType) or preferred_type is None
            else HintType(str(preferred_type).strip().upper())
        )

        # Before any cell is opened
        if not revealed_list:
            if start_cell is not None:
                sc = [int(start_cell[0]), int(start_cell[1])]
                sig = _build_signature(
                    hint_type=HintType.SAFE_CELL,
                    suggested_cell=sc,
                    revealed_cells=revealed_list,
                    flagged_cells=flagged_list,
                    trust_player_flags=trust_player_flags,
                )
                return {
                    "hintType": HintType.SAFE_CELL.value,
                    "suggestedCell": sc,
                    "relatedCells": [sc],
                    "equivalentCells": [],
                    "technique": "FIXED_START_CELL",
                    "explanation": (
                        f"Màn chơi cố định này có điểm bắt đầu an toàn được xác định trước tại ô ({sc[0]}, {sc[1]})."
                    ),
                    "isDeduction": True,
                    "isProbability": False,
                    "isExact": True,
                    "mineProbability": 0.0,
                    "safeProbability": 1.0,
                    "warnings": [],
                    "chargesPenalty": False,
                    "hintSignature": sig,
                }
            center = [height // 2, width // 2]
            sig = _build_signature(
                hint_type=HintType.LOGIC_EXPLANATION,
                suggested_cell=center,
                revealed_cells=revealed_list,
                flagged_cells=flagged_list,
                trust_player_flags=trust_player_flags,
            )
            return {
                "hintType": HintType.LOGIC_EXPLANATION.value,
                "suggestedCell": center,
                "relatedCells": [center],
                "equivalentCells": [],
                "technique": "FIRST_CLICK_SAFETY",
                "explanation": (
                    f"Chưa có ô nào được mở. Theo quy tắc First-Click Safety ({first_click_mode}), "
                    f"lượt mở đầu tiên (ví dụ giữa bảng tại ({center[0]}, {center[1]})) luôn được bảo vệ an toàn."
                ),
                "isDeduction": True,
                "isProbability": False,
                "isExact": True,
                "mineProbability": 0.0,
                "safeProbability": 1.0,
                "warnings": [],
                "chargesPenalty": False,
                "hintSignature": sig,
            }

        # Step 1: Run Phase 5 Logic Solver strictly on observable clues
        solver_res = MinesweeperSolver.analyze(
            width=width,
            height=height,
            mine_count=mine_count,
            adjacent_mine_counts=adjacent_mine_counts,
            revealed_cells=revealed_list,
            flagged_cells=flagged_list,
            config=SolverConfig(
                trust_player_flags=trust_player_flags,
                max_states=max_states,
                timeout_seconds=timeout_seconds,
            ),
        )
        warnings = list(solver_res.get("warnings", []))

        if solver_res["status"] == SolverStatus.CONTRADICTION.value:
            sig = _build_signature(
                hint_type=HintType.NO_LOGIC_MOVE,
                suggested_cell=None,
                revealed_cells=revealed_list,
                flagged_cells=flagged_list,
                trust_player_flags=trust_player_flags,
            )
            return {
                "hintType": HintType.NO_LOGIC_MOVE.value,
                "suggestedCell": None,
                "relatedCells": solver_res.get("contradictionFlags", []),
                "equivalentCells": [],
                "technique": "CONTRADICTION_DETECTED",
                "explanation": solver_res["message"],
                "isDeduction": False,
                "isProbability": False,
                "isExact": False,
                "mineProbability": None,
                "safeProbability": None,
                "warnings": warnings,
                "chargesPenalty": False,
                "hintSignature": sig,
            }

        steps = solver_res.get("steps", [])
        deduction_steps = [s for s in steps if s.get("isDeduction")]
        safe_cells = solver_res.get("safeCells", [])
        mine_cells = solver_res.get("mineCells", [])

        # Requested rule explanation explicitly
        if pref == HintType.LOGIC_EXPLANATION and deduction_steps:
            st0 = deduction_steps[0]
            target = (
                st0["safeCells"][0]
                if st0.get("safeCells")
                else (st0["mineCells"][0] if st0.get("mineCells") else None)
            )
            related = cls._collect_related(st0)
            sig = _build_signature(
                hint_type=HintType.LOGIC_EXPLANATION,
                suggested_cell=target,
                revealed_cells=revealed_list,
                flagged_cells=flagged_list,
                trust_player_flags=trust_player_flags,
            )
            return {
                "hintType": HintType.LOGIC_EXPLANATION.value,
                "suggestedCell": target,
                "relatedCells": related,
                "equivalentCells": [],
                "technique": st0["technique"],
                "explanation": st0["explanation"],
                "isDeduction": True,
                "isProbability": False,
                "isExact": True,
                "mineProbability": 0.0 if st0.get("safeCells") else (1.0 if st0.get("mineCells") else None),
                "safeProbability": 1.0 if st0.get("safeCells") else (0.0 if st0.get("mineCells") else None),
                "warnings": warnings,
                "chargesPenalty": True,
                "hintSignature": sig,
            }

        # Guaranteed Safe Cell Hint (priority 1)
        if pref in (None, HintType.SAFE_CELL, HintType.LOGIC_EXPLANATION) and safe_cells:
            chosen = safe_cells[0]
            step_match = next(
                (s for s in deduction_steps if chosen in s.get("safeCells", [])),
                deduction_steps[0] if deduction_steps else None,
            )
            technique = step_match["technique"] if step_match else "LOGIC_DEDUCTION"
            explanation = (
                step_match["explanation"]
                if step_match
                else f"Ô ({chosen[0]}, {chosen[1]}) được chứng minh 100% an toàn bằng suy luận logic."
            )
            related = cls._collect_related(step_match) if step_match else [chosen]
            sig = _build_signature(
                hint_type=HintType.SAFE_CELL,
                suggested_cell=chosen,
                revealed_cells=revealed_list,
                flagged_cells=flagged_list,
                trust_player_flags=trust_player_flags,
            )
            return {
                "hintType": HintType.SAFE_CELL.value,
                "suggestedCell": chosen,
                "relatedCells": related,
                "equivalentCells": [c for c in safe_cells if c != chosen],
                "technique": technique,
                "explanation": f"Gợi ý ô an toàn ({chosen[0]}, {chosen[1]}): {explanation}",
                "isDeduction": True,
                "isProbability": False,
                "isExact": True,
                "mineProbability": 0.0,
                "safeProbability": 1.0,
                "warnings": warnings,
                "chargesPenalty": True,
                "hintSignature": sig,
            }

        # Guaranteed Mine Cell Hint (priority 2 when no safe cell available or requested MINE_CELL)
        unflagged_mines = [m for m in mine_cells if m not in flagged_list]
        target_mines = unflagged_mines or mine_cells
        if pref in (None, HintType.MINE_CELL) and target_mines:
            chosen = target_mines[0]
            step_match = next(
                (s for s in deduction_steps if chosen in s.get("mineCells", [])),
                deduction_steps[0] if deduction_steps else None,
            )
            technique = step_match["technique"] if step_match else "LOGIC_DEDUCTION"
            explanation = (
                step_match["explanation"]
                if step_match
                else f"Ô ({chosen[0]}, {chosen[1]}) được chứng minh 100% là mìn."
            )
            related = cls._collect_related(step_match) if step_match else [chosen]
            sig = _build_signature(
                hint_type=HintType.MINE_CELL,
                suggested_cell=chosen,
                revealed_cells=revealed_list,
                flagged_cells=flagged_list,
                trust_player_flags=trust_player_flags,
            )
            return {
                "hintType": HintType.MINE_CELL.value,
                "suggestedCell": chosen,
                "relatedCells": related,
                "equivalentCells": [c for c in target_mines if c != chosen],
                "technique": technique,
                "explanation": f"Gợi ý ô chắc chắn là mìn ({chosen[0]}, {chosen[1]}): {explanation}",
                "isDeduction": True,
                "isProbability": False,
                "isExact": True,
                "mineProbability": 1.0,
                "safeProbability": 0.0,
                "warnings": warnings,
                "chargesPenalty": True,
                "hintSignature": sig,
            }

        # No guaranteed logical move -> check Probability fallback if permitted
        if not allow_probability:
            sig = _build_signature(
                hint_type=HintType.NO_LOGIC_MOVE,
                suggested_cell=None,
                revealed_cells=revealed_list,
                flagged_cells=flagged_list,
                trust_player_flags=trust_player_flags,
            )
            return {
                "hintType": HintType.NO_LOGIC_MOVE.value,
                "suggestedCell": None,
                "relatedCells": [],
                "equivalentCells": [],
                "technique": "LOGIC_STUCK",
                "explanation": (
                    "Không có nước đi chắc chắn thuần logic ở trạng thái hiện tại "
                    "(gợi ý xác suất đang tắt)."
                ),
                "isDeduction": False,
                "isProbability": False,
                "isExact": False,
                "mineProbability": None,
                "safeProbability": None,
                "warnings": warnings,
                "chargesPenalty": False,
                "hintSignature": sig,
            }

        prob_res = ProbabilityAnalyzer.analyze(
            width=width,
            height=height,
            mine_count=mine_count,
            adjacent_mine_counts=adjacent_mine_counts,
            revealed_cells=revealed_list,
            flagged_cells=flagged_list,
            config=ProbabilityConfig(
                trust_player_flags=trust_player_flags,
                max_states=max_states,
                timeout_seconds=timeout_seconds,
                allow_estimation=True,
            ),
        )
        prob_warnings = list(dict.fromkeys(warnings + prob_res.get("warnings", [])))
        prob_status = prob_res.get("probabilityStatus", ProbabilityStatus.UNAVAILABLE.value)
        lowest_cells = [
            c for c in prob_res.get("lowestRiskCells", []) if c not in flagged_list
        ] or prob_res.get("lowestRiskCells", [])

        if prob_status in (ProbabilityStatus.EXACT.value, ProbabilityStatus.ESTIMATED.value) and lowest_cells:
            chosen = lowest_cells[0]
            cell_info = prob_res["cellProbabilities"][f"{chosen[0]},{chosen[1]}"]
            is_exact = bool(cell_info["isExact"])
            p_mine = float(cell_info["mineProbability"])
            p_safe = float(cell_info["safeProbability"])
            qual = "chính xác" if is_exact else "ƯỚC LƯỢNG"
            sig = _build_signature(
                hint_type=HintType.PROBABILITY_HINT,
                suggested_cell=chosen,
                revealed_cells=revealed_list,
                flagged_cells=flagged_list,
                trust_player_flags=trust_player_flags,
            )
            return {
                "hintType": HintType.PROBABILITY_HINT.value,
                "suggestedCell": chosen,
                "relatedCells": lowest_cells,
                "equivalentCells": lowest_cells[1:],
                "technique": cell_info["calculationMethod"],
                "explanation": (
                    f"Không có kết luận logic chắc chắn. Ô ({chosen[0]}, {chosen[1]}) có xác suất mìn thấp nhất "
                    f"({p_mine * 100:.1f}% mìn / {p_safe * 100:.1f}% an toàn, mức {qual}). "
                    "Đây chỉ là lựa chọn rủi ro thấp nhất, KHÔNG phải ô chắc chắn an toàn."
                ),
                "isDeduction": False,
                "isProbability": True,
                "isExact": is_exact,
                "probabilityStatus": prob_status,
                "mineProbability": p_mine,
                "safeProbability": p_safe,
                "warnings": prob_warnings,
                "chargesPenalty": True,
                "hintSignature": sig,
            }

        sig = _build_signature(
            hint_type=HintType.NO_LOGIC_MOVE,
            suggested_cell=None,
            revealed_cells=revealed_list,
            flagged_cells=flagged_list,
            trust_player_flags=trust_player_flags,
        )
        return {
            "hintType": HintType.NO_LOGIC_MOVE.value,
            "suggestedCell": None,
            "relatedCells": [],
            "equivalentCells": [],
            "technique": prob_res.get("status", "UNAVAILABLE"),
            "explanation": (
                "Không tìm được bước suy luận chắc chắn và phân tích xác suất đang vượt giới hạn tài nguyên."
            ),
            "isDeduction": False,
            "isProbability": False,
            "isExact": False,
            "mineProbability": None,
            "safeProbability": None,
            "warnings": prob_warnings,
            "chargesPenalty": False,
            "hintSignature": sig,
        }

    @staticmethod
    def _collect_related(step: dict[str, Any] | None) -> list[list[int]]:
        if not step:
            return []
        coords: set[tuple[int, int]] = set()
        for cell in step.get("affectedCells", []):
            coords.add((int(cell[0]), int(cell[1])))
        for ref in step.get("constraintReferences", []):
            if "cell" in ref:
                c = ref["cell"]
                coords.add((int(c[0]), int(c[1])))
        return sorted([[r, c] for r, c in coords])
