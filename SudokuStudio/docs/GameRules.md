# Sudoku Studio — Game Rules & Specification (Phase 1)

## 1. Board Configurations & Unified Symbol Sets
| Size | Box Dimensions | Valid Symbols (`symbols`) | Empty Representation (Canonical) |
| :--- | :--- | :--- | :--- |
| `4×4` | `2×2` (`boxRows=2, boxColumns=2`) | `"1"`, `"2"`, `"3"`, `"4"` | `null` |
| `9×9` | `3×3` (`boxRows=3, boxColumns=3`) | `"1"`, `"2"`, `"3"`, `"4"`, `"5"`, `"6"`, `"7"`, `"8"`, `"9"` | `null` |
| `16×16` | `4×4` (`boxRows=4, boxColumns=4`) | `"1".."9"`, `"A".."G"` | `null` |

- Every row, every column, and every `boxRows × boxColumns` block must contain each symbol in `symbols` **at most once** (while solving) and **exactly once** (when completed).
- Empty cells are represented **exclusively as `null` (`None` in Python)** inside Engine, Solver, and exported JSON.

---

## 2. Canonical Data vs Compatibility Input Rules
- **Canonical Grid**: `list[list[str | None]]` matching `size × size`.
- **Compatibility Normalization (Text & JSON Parsers only)**:
  - Input empty tokens `0` (integer or string), `.`, `""`, and `null` normalize to `null`.
  - For `16×16`, lowercase `a`–`g` normalize to uppercase `A`–`G`.
  - Unrecognized characters (e.g., `"0"` as a filled symbol, `"5"` on `4×4`, `"H"` or `"10"` on `16×16`) are strictly rejected with `INVALID_SYMBOL` / `INVALID_INPUT`.
- **Text Input Format (`Solver` / `Importer`)**:
  - Exactly `size` non-empty rows; each row contains `size` symbols (contiguous single-char lines such as `530070000` or whitespace/comma-separated tokens).
  - Empty positions in text may be `.` or `0` (normalized to `null`).

---

## 3. Gameplay Error Checking (Always On)
Error checking is always active and updates immediately after any cell edit (`enter`, `replace`, `clear`):
- **Empty cells (`null`) are never flagged as errors.**
- **Given cells (`is_given = true`) cannot be modified** (`INVALID_GIVEN`).
- **Candidate notes do not count as real cell values** and never trigger duplicate or answer errors.

### Two Explicit Error Categories
1. **Rule Errors (Always checked for all levels)**:
   - `DUPLICATE_ROW`: symbol appears more than once in the same row.
   - `DUPLICATE_COLUMN`: symbol appears more than once in the same column.
   - `DUPLICATE_BOX`: symbol appears more than once in the same `boxRows × boxColumns` block.
2. **Answer / Satisfiability Errors (Depends on level uniqueness)**:
   - **Unique Solution (`hasUniqueSolution = true` and `solution` present)**:
     - Any non-`null` entry differing from `solution[r][c]` is immediately flagged as an answer mismatch error (alongside any rule conflicts).
   - **Multiple Solutions or Unconfirmed Answer**:
     - **Never** compares against a single arbitrary solution.
     - Runs rule validation + bounded CSP satisfiability check (`SudokuSolver`) to verify whether the board remains solvable.
     - Never marks a move wrong solely because it differs from the first discovered solution.
     - Never confuses `SEARCH_LIMIT_REACHED` with `NO_SOLUTION`.

### Completion Condition
A puzzle is completed **only** when:
1. Zero cells are `null`,
2. Zero rule conflicts exist (`DUPLICATE_ROW`, `DUPLICATE_COLUMN`, `DUPLICATE_BOX`),
3. Every row, column, and block contains a complete permutation of `symbols` (for unique levels, this matches the verified `solution`; for multi-solution levels, any complete valid Sudoku grid matching the givens wins).

---

## 4. Solver Techniques & SolutionPlayer Contract
- **Logical techniques (executed prior to Backtracking)**:
  1. `NAKED_SINGLE` — only 1 legal candidate remains in a cell.
  2. `HIDDEN_SINGLE` — a symbol can appear in only 1 cell within a row, column, or box.
  3. `NAKED_PAIR` — 2 cells in a unit share the exact same 2 candidates, eliminating them from peers in that unit.
  4. `HIDDEN_PAIR` — 2 symbols in a unit are restricted to the same 2 cells, eliminating other candidates from those 2 cells.
  5. `POINTING_PAIR` — candidates for a symbol inside a box lie on a single row/column, eliminating that symbol from the rest of the row/column outside the box.
  6. `BOX_LINE_REDUCTION` — candidates for a symbol on a row/column fall inside a single box, eliminating that symbol from the rest of that box.
  7. `X_WING` — a symbol is restricted to the exact same 2 columns in 2 rows (or vice versa), eliminating it from those columns in all other rows.
- **Backtracking (`MRV + Forward Checking`)**:
  - Pick the unassigned cell with the fewest legal candidates (`MRV`).
  - Record `BACKTRACKING_GUESS` (`isGuess = true`), propagate constraints; if contradiction occurs record `BACKTRACKING_CONTRADICTION` (`isContradiction = true`) and backtrack (`Undo State`).
  - Solver never presents a guess as a deterministic deduction.
- **5 Solver Statuses**: `INVALID_INPUT`, `NO_SOLUTION`, `UNIQUE_SOLUTION`, `MULTIPLE_SOLUTIONS`, `SEARCH_LIMIT_REACHED`.

---

## 5. Difficulty Classification (`DifficultyAnalyzer`)
Difficulty combines **both** empty-cell statistics (using size-specific thresholds) **and** highest required Solver technique + total deduction steps + Backtracking requirement:
- **Size-specific empty-cell thresholds** (separate tables for `4×4` [16 cells], `9×9` [81 cells], `16×16` [256 cells]).
- **Technique complexity tiers**:
  - `easy`: `NAKED_SINGLE` / `HIDDEN_SINGLE` only + lower empty-cell range for that size.
  - `medium`: Requires `NAKED_PAIR` / `HIDDEN_PAIR` / `POINTING_PAIR` / `BOX_LINE_REDUCTION` or higher single density.
  - `hard`: Requires `X_WING` or high empty-cell ratio with multi-step chaining.
  - `expert`: Requires `BACKTRACKING_GUESS` (or hits advanced chaining at maximum empty-cell tier for that size).
- Two puzzles with identical empty-cell counts but different required techniques will **never** be forced into the same difficulty when techniques differ.

---

## 6. Default Scoring (`ScoreManager`)
$$\text{Score} = \max(0,\ \text{Base} + \text{NoHintBonus} + \text{NoErrorBonus} - \text{HintPenalty} - \text{ErrorPenalty})$$
- **Defaults**:
  - `Base`: `100`
  - `NoHintBonus`: `20` (if `hintsUsed == 0`)
  - `NoErrorBonus`: `20` (if `errors == 0`)
  - `HintPenalty`: `5 × hintsUsed`
  - `ErrorPenalty`: `2 × errors`
- Fully configurable per size and difficulty; supports **no-score mode** (`enabled = false`); never hardcoded in UI.
