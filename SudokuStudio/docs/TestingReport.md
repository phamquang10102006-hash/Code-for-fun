# Sudoku Studio — Testing & Benchmark Report (Phase 9 & 10)

## 1. Test Coverage Summary
- **Engine (`test_engine.py`)**: Tested across `4×4`, `9×9`, `16×16`, and custom `6×6` (`2×3`) grids: empty board, valid completion, `DUPLICATE_ROW`, `DUPLICATE_COLUMN`, `DUPLICATE_BOX`, `INVALID_SYMBOL`, simultaneous multi-errors, `INVALID_GIVEN` protection, exact box coordinates, and canonical `null` JSON/Text normalization (`a–g` → `A–G`).
- **Creator & Difficulty (`test_creator_and_difficulty.py`)**: Multi-size unique puzzle generation (`4×4`, `9×9`, `16×16`), `DifficultyAnalyzer` verifying two `9×9` puzzles with exact same `50` empty cells (`Singles` vs `Backtracking`) receive different difficulties (`medium` vs `expert`), and CRUD + JSON canonical `null` import/export.
- **Solver (`test_solver_comprehensive.py`)**: Pure logic techniques (`NAKED_SINGLE`, `HIDDEN_SINGLE`, `NAKED_PAIR`, `HIDDEN_PAIR`, `POINTING_PAIR`, `BOX_LINE_REDUCTION`, `X_WING`), Backtracking lifecycle (`BACKTRACKING_GUESS`, `BACKTRACKING_CONTRADICTION`, `BACKTRACKING_RECOVERY`), all 5 statuses across `4×4`, `9×9`, `16×16`, plus Solver API & UI controls.
- **Gameplay (`test_gameplay.py`)**: Always-on rule & answer error checking on unique levels, CSP multi-solution acceptance without false errors, candidate notes isolation, and completion scoring across `4×4`, `9×9`, `16×16`.
- **Hint, SolutionPlayer & Persistence (`test_hint_player_and_persistence.py`)**: Logical vs Backtracking hints, contradiction/insufficient-info guards, step player navigation without fabricated history, isolated `data/progress/` persistence with `puzzleSignature` incompatibility detection, and play history.
- **End-to-End Integration & `16×16` Benchmarks (`test_integration_and_benchmarks.py`)**: Full E2E flow across `4×4`, `9×9`, `16×16`, plus `Puzzle_Game` hub mounting at `/games/sudoku/` alongside `/games/number-match/` and `/games/nonogram/`.

---

## 2. Solver Performance & Memory Benchmarks (`tracemalloc`)

Observed via `pytest SudokuStudio/tests/test_integration_and_benchmarks.py SudokuStudio/tests/test_solver_comprehensive.py -v -s`:

| Size / Case | Status | States Explored | Elapsed (`elapsedMs`) | Peak Memory (`tracemalloc`) | Steps |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `4×4` (`medium`) | `UNIQUE_SOLUTION` | 1 | `4.52 ms` | `34.7 KB` | 9 |
| `9×9` (`medium`) | `UNIQUE_SOLUTION` | 1 | `15.68 ms` | `273.6 KB` | 50 |
| `16×16` (`easy`) | `UNIQUE_SOLUTION` | 1 | `48.48 ms` | `738.7 KB` | 100 |
| `16×16` (`medium`) | `UNIQUE_SOLUTION` | 1 | `60.59 ms` | `955.7 KB` | 132 |
| `16×16` empty (`max_states=2`) | `SEARCH_LIMIT_REACHED` | 2 | < 2 ms | bounded | 0 |

## 3. Performance Boundaries & Limits
- Not all arbitrary sparse `16×16` puzzles can be proven unique in fixed wall time without hitting search bounds; `SudokuSolver` enforces `max_states`, `timeout_seconds`, and a `1500`-step trace cap, returning `SEARCH_LIMIT_REACHED` instead of hanging or misreporting `NO_SOLUTION`.
- Frontend solver requests use `AbortController` to cancel active requests automatically when switching views or leaving the page (`pagehide`).
