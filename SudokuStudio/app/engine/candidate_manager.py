"""CandidateManager: dynamic candidate-set computation and undo snapshots."""

from __future__ import annotations

from copy import deepcopy

from .sudoku_board import SudokuBoard


class CandidateManager:
    """Computes and maintains legal candidate symbols per cell for any BoardConfig."""

    def __init__(self, board: SudokuBoard) -> None:
        self.size: int = board.size
        self.symbols: tuple[str, ...] = board.symbols
        self._candidates: list[list[set[str]]] = [
            [set() for _ in range(self.size)] for _ in range(self.size)
        ]
        self._snapshots: list[list[list[set[str]]]] = []
        self.refresh_all(board)

    def refresh_all(self, board: SudokuBoard) -> None:
        """Recompute candidate sets for every cell strictly from current board placements."""
        all_syms = set(self.symbols)
        for r in range(self.size):
            for c in range(self.size):
                if board.cells[r][c].value is not None:
                    self._candidates[r][c] = set()
                    board.cells[r][c].candidates = set()
                    continue
                used = {
                    board.cells[pr][pc].value
                    for pr, pc in board.get_peers(r, c)
                    if board.cells[pr][pc].value is not None
                }
                allowed = all_syms - used
                self._candidates[r][c] = allowed
                board.cells[r][c].candidates = set(allowed)

    def get_candidates(self, r: int, c: int) -> set[str]:
        return set(self._candidates[r][c])

    def set_candidates(self, r: int, c: int, values: set[str], board: SudokuBoard | None = None) -> None:
        clean = {v for v in values if v in self.symbols}
        self._candidates[r][c] = clean
        if board is not None:
            board.cells[r][c].candidates = set(clean)

    def eliminate(self, r: int, c: int, symbol: str, board: SudokuBoard | None = None) -> bool:
        """Remove `symbol` from cell `(r, c)` candidates; returns True if removed."""
        if symbol in self._candidates[r][c]:
            self._candidates[r][c].remove(symbol)
            if board is not None:
                board.cells[r][c].candidates = set(self._candidates[r][c])
            return True
        return False

    def assign(self, board: SudokuBoard, r: int, c: int, symbol: str) -> list[tuple[int, int, str]]:
        """Clear cell `(r, c)` candidates and eliminate `symbol` from all peer cells.

        Returns list of `(pr, pc, eliminated_symbol)` changes for incremental undo.
        """
        changes: list[tuple[int, int, str]] = []
        for other in list(self._candidates[r][c]):
            if other != symbol:
                changes.append((r, c, other))
        self._candidates[r][c] = set()
        board.cells[r][c].candidates = set()
        for pr, pc in board.get_peers(r, c):
            if self.eliminate(pr, pc, symbol, board=board):
                changes.append((pr, pc, symbol))
        return changes

    def has_empty_domain(self, board: SudokuBoard) -> tuple[int, int] | None:
        """Return coordinates of any empty cell with 0 remaining legal candidates, else None."""
        for r in range(self.size):
            for c in range(self.size):
                if board.cells[r][c].value is None and len(self._candidates[r][c]) == 0:
                    return (r, c)
        return None

    def push_snapshot(self) -> None:
        self._snapshots.append(deepcopy(self._candidates))

    def pop_snapshot(self, board: SudokuBoard | None = None) -> bool:
        if not self._snapshots:
            return False
        self._candidates = self._snapshots.pop()
        if board is not None:
            for r in range(self.size):
                for c in range(self.size):
                    board.cells[r][c].candidates = set(self._candidates[r][c])
        return True

    def clone(self) -> "CandidateManager":
        copy_mgr = object.__new__(CandidateManager)
        copy_mgr.size = self.size
        copy_mgr.symbols = self.symbols
        copy_mgr._candidates = deepcopy(self._candidates)
        copy_mgr._snapshots = deepcopy(self._snapshots)
        return copy_mgr
