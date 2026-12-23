# Nonogram Studio — Testing & Benchmark Report (Phase 9)

## 1. Test Suite Summary

| Suite | File(s) | Passed | Failed | Skipped |
| :--- | :--- | :---: | :---: | :---: |
| NonogramStudio | `test_engine.py`, `test_creator_and_solver.py`, `test_solver_comprehensive.py`, `test_gameplay.py`, `test_hint_and_player.py`, `test_integration_and_benchmarks.py` | **26** | 0 | 0 |
| Puzzle_Game Hub | `Puzzle_Game/tests/test_hub.py` | **3** | 0 | 0 |
| NumberMatchStudio | `NumberMatchStudio/tests/*.py` | **32** | 0 | 0 |

---

## 2. Covered Edge Cases & Bugs Fixed

### Boundary & Input Validation Cases Covered
- `1x1` all-white (`[] / []`) and `1x1` all-black (`[1] / [1]`).
- `5x5` all-white and `5x5` all-black.
- Rectangular grids (`2x7`, `3x5`, `6x5`).
- Dense alternating clues (`[1, 1, 1, 1, 1, 1]` on width `11`).
- Oversized clues, missing fields, boolean/float elements, negative integers, invalid text characters, mismatched row/column totals (`INVALID_INPUT`).
- `NO_SOLUTION`, `UNIQUE_SOLUTION`, `MULTIPLE_SOLUTIONS`, and `SEARCH_LIMIT_REACHED`.
- End-to-end flow: `Creator -> Generate Clues -> Uniqueness Check -> Save -> Hint -> Play -> Score -> Solver -> SolutionPlayer`.

### Bugs Identified & Fixed During Verification
1. **Default `smile-5x5` clue sums**: Fixed mismatched column clues in `LevelManager._default_sample_levels()` by generating clues directly via `ClueGenerator.generate_clues()` from each sample's binary answer.
2. **Stateless Play duplicate-error guard**: Upgraded `GameManager._refresh_contradiction_state()` to re-evaluate the new move after masking out pre-existing contradicting cells so unrelated valid moves do not incur repeated `-2` penalties while an unfixed contradiction exists.

---

## 3. Solver Performance Benchmarks (`DP Line Solver` + `MCF Backtracking`)

Measured via `pytest NonogramStudio/tests/test_integration_and_benchmarks.py -s`:

| Size | Result Status | States Explored | Solver Elapsed (`elapsed_ms`) | Wall Time (`wall_ms`) |
| :--- | :--- | :---: | :---: | :---: |
| `5x5` | `UNIQUE_SOLUTION` | 1 | `0.24 ms` | `0.25 ms` |
| `10x10` | `MULTIPLE_SOLUTIONS` | 5 | `3.51 ms` | `3.54 ms` |
| `15x15` | `MULTIPLE_SOLUTIONS` | 10 | `19.41 ms` | `19.49 ms` |
| `20x20` | `MULTIPLE_SOLUTIONS` | 16 | `51.35 ms` | `51.55 ms` |
| `25x25` | `MULTIPLE_SOLUTIONS` | 21 | `99.29 ms` | `99.46 ms` |

- Under a tight `max_states=5` cap on an ambiguous `25x25` (`[[1]] * 25`), `PuzzleSolver.solve()` exits immediately with `status="SEARCH_LIMIT_REACHED"` and `limit_hit="max_states"`, preventing UI/server hangs without falsely claiming `NO_SOLUTION`.
