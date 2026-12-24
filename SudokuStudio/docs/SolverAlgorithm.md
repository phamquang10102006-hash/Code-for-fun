# Sudoku Studio — Solver Algorithm Architecture

## 1. Size-Agnostic Bitmask CSP Engine
`SudokuSolver` represents candidate sets for any `size × size` grid as `int` bitmasks (`(1 << size) - 1`), making candidate intersections, unions, and bit counts (`bit_count()`) uniform and fast across `4×4`, `9×9`, and `16×16`.

## 2. Deterministic Logic Propagation (Before Backtracking)
On each propagation pass, `SudokuSolver` runs 7 human-style deduction techniques in strict order of simplicity before ever branching:
1. **`NAKED_SINGLE`**: Cell has `mask.bit_count() == 1`.
2. **`HIDDEN_SINGLE`**: Symbol appears in exactly 1 cell of a row, column, or `boxRows × boxColumns` block.
3. **`NAKED_PAIR`**: Two cells in a unit share the same 2-bit candidate mask; eliminates those bits from unit peers.
4. **`HIDDEN_PAIR`**: Two symbols in a unit are restricted to the exact same 2 cells; trims all extra bits from those 2 cells.
5. **`POINTING_PAIR`**: All occurrences of a symbol in a box share one row or column; eliminates it outside the box along that line.
6. **`BOX_LINE_REDUCTION`**: All occurrences of a symbol on a row or column lie inside one box; eliminates it from the rest of that box.
7. **`X_WING`**: Symbol restricted to the same 2 secondary indices in 2 primary lines eliminates that symbol from the secondary lines across all other rows/columns.

## 3. MRV Backtracking, Undo State & Memoization
- When logic stabilizes with empty cells remaining (and `allow_backtracking=True`), DFS selects the cell with Minimum Remaining Values (`pick_mrv_cell`), clones/restores candidate masks (Forward Checking + Undo State), and skips dead canonical board states (`dead_states`, cached only when a branch finishes cleanly with `0` solutions without hitting resource limits).
- Recorded `SolutionStep` history explicitly tags deterministic steps (`isGuess=False`), search guesses (`BACKTRACKING_GUESS`, `isGuess=True`), failed branches (`BACKTRACKING_CONTRADICTION`, `isContradiction=True`), and state recovery (`BACKTRACKING_RECOVERY`).
- Step history length is capped at `1500` steps to protect memory on deep `16×16` searches.

## 4. Resource Limits & 5 Statuses
Limits enforced: `max_states`, `timeout_seconds`, `max_solutions` (default `2` for uniqueness checks).
- `INVALID_INPUT` • `NO_SOLUTION` • `UNIQUE_SOLUTION` • `MULTIPLE_SOLUTIONS` • `SEARCH_LIMIT_REACHED` (never misclassified as `NO_SOLUTION`).
