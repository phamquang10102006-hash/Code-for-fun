# Nonogram Studio — Game Rules & Specification (Phase 1)

## 1. Board & Cell States
- Supported sizes: arbitrary `height x width` (`5x5`, `10x10`, `15x15`, `20x20`, `25x25`, and custom rectangular grids such as `1x1`, `6x10`, etc.).
- Every cell holds one of three `CellState` values:
  - `UNKNOWN`: Not yet determined.
  - `FILLED`: Painted black/active.
  - `EMPTY`: Marked white / crossed (`X`), confirmed empty.

## 2. Clue Convention & Generation
- A line clue lists the lengths of contiguous `FILLED` runs in left-to-right (rows) or top-to-bottom (columns) order.
  - Example: `[0, 1, 1, 1, 0, 1, 1, 0]` -> `[3, 2]`.
- **Empty (all-white) line standard**:
  - Canonical internal & exported JSON representation is **`[]`** (never `[0]`).
  - Input parsers normalize blank lines, `.`, `0`, `[]`, and compatibility-mode `[0]` into `[]`.
- Every clue element must be an integer `>= 1`, and for a line of length $L$ with runs $c_1, \dots, c_k$, the minimum required space satisfies:
  $$\sum_{i=1}^{k} c_i + \max(0, k - 1) \le L$$

## 3. Text Input Format (Solver & Importer)
```text
Rows:
1
3
1 1
3, 1
5

Columns:
1
3
5
3
1
```
- Accepts `Rows:` / `rows:` and `Columns:` / `columns:` (both blocks required).
- Accepts space or comma separators (`1 1` or `3, 1`).
- Accepts blank lines, `.`, `0`, or `[]` for all-white lines (normalized to `[]`).
- `height` = number of parsed rows; `width` = number of parsed columns.
- Rejects negative numbers, floats/decimals, non-numeric tokens, clues exceeding line size, or mismatched total sum between `Rows` and `Columns`.

## 4. Creator Rules & Multi-cell Painting
- Cells toggle cleanly via single click or **click-and-drag** (desktop) / **touch-and-swipe** (mobile).
- **Single-visit-per-stroke guarantee**: During a single drag/swipe gesture using a chosen tool (`FILLED`, `EMPTY`, or `UNKNOWN`), each cell is processed at most once (`visitedSet`) so moving back over a cell never flickers or reverts unexpectedly.
- Undo/Redo exists **strictly inside the Level Creator editor** (not part of gameplay).
- Clues regenerate automatically whenever the Creator board changes.

## 5. Gameplay & Validation Modes
- Players mark cells `FILLED`, `EMPTY` (`X`), or clear back to `UNKNOWN` (no auto-filling missing cells unless requested).
- **Validation Mode 1 — Puzzle Validation (Default)**:
  - Checks whether the player's current board remains **satisfiable** under the puzzle clues (whether any contradiction makes the puzzle unsolvable).
  - Never penalizes a cell just because it differs from the creator's original answer when multiple valid solutions exist (`MULTIPLE_SOLUTIONS`).
- **Validation Mode 2 — Answer Validation (Opt-in)**:
  - Activated only when the player explicitly selects comparison against the saved `Original Answer`.
- **Win Condition**:
  - Completed when all cells are determined (`FILLED`/`EMPTY` matching clues across all rows and columns), or when `UNKNOWN` cells are resolved and every row and column clue matches `ClueGenerator` output. All valid solutions are accepted in Puzzle Validation mode.

## 6. ScoreManager Rules
- Configurable per level and difficulty, with support for a **no-score mode** (`enabled = false`).
- Formula never hard-coded in UI:
  $$\text{Score} = \max(0,\ \text{Base} + \text{Bonus} - \text{Penalty})$$
- **Default Values**:
  - Level completion (`Base`): `+100`
  - No hints used (`Bonus`): `+20`
  - Zero errors (`Bonus`): `+20`
  - Each Hint used (`Penalty`): `-5`
  - Each move creating a new contradiction error (`Penalty`): `-2`
- **Strict Constraints**:
  - No points awarded per individual correct cell.
  - No penalty merely for toggling/changing a cell state when no contradiction exists.
  - Same error state cannot be counted repeatedly unless a new move creates a new error.
  - Score never drops below `0`.

## 7. Large Puzzle Solver & Result Classification
- **Small / Medium boards**: Can enumerate valid line patterns bounded by `max_line_patterns`.
- **Large boards (`20x20`, `25x25`)**: Uses **Dynamic Programming Line Solver** (computing guaranteed `FILLED`/`EMPTY` cells along each line without storing exponential pattern combinations) + Constraint Propagation + Domain Reduction + Most-Constrained-First Backtracking + Memoization.
- **Mandatory Limits**: `max_states`, `timeout_seconds`, `max_solutions`, `max_line_patterns`.
- **Exact Result Statuses**:
  - `INVALID_INPUT`
  - `NO_SOLUTION` (only when search proves zero solutions exist without hitting limits)
  - `UNIQUE_SOLUTION`
  - `MULTIPLE_SOLUTIONS` (can stop early once 2 solutions are found during uniqueness check)
  - `SEARCH_LIMIT_REACHED` (never misreported as `NO_SOLUTION`)

## 8. Hint System & SolutionPlayer
- **HintManager**: Only suggests cells/lines that are logically guaranteed (`Logical Certainty` from line DP/cross-reference or intersection across valid solutions), always paired with a clear explanation (e.g. `FULL_LINE`, `OVERLAP`, `CROSS_REFERENCE`). Never picks a random cell from an arbitrary solution.
- **SolutionPlayer**: Replays real recorded solver reasoning steps (`Next`, `Previous`, `Play`, `Pause`, `Reset`, playback speed), distinguishing deterministic deductions (`isGuess = false`) from search guesses (`isGuess = true`, `BACKTRACKING_GUESS`). Never fabricates explanations when step history is absent.
