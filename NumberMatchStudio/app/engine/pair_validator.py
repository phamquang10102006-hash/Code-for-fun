"""PairValidator: validates Number Match pair value rules."""

from __future__ import annotations


class PairValidator:
    """Checks whether two numeric values satisfy isValidPair(a, b)."""

    @staticmethod
    def is_valid_pair(a: int | None, b: int | None) -> bool:
        if a is None or b is None:
            return False
        if isinstance(a, bool) or isinstance(b, bool):
            return False
        if not (1 <= a <= 9 and 1 <= b <= 9):
            return False
        return a == b or (a + b == 10)

    @staticmethod
    def explain_pair(a: int | None, b: int | None) -> str | None:
        if not PairValidator.is_valid_pair(a, b):
            return None
        if a == b:
            return f"equal ({a} == {b})"
        return f"sum_to_10 ({a} + {b} == 10)"
