# Nonogram Studio — 10-Phase Development Plan (Phase 1)

All phases below are synchronized with the Specification Update so no rule conflicts exist across phases.

## Phase Overview
1. **Phase 1 — Architecture & Design** *(Completed in this document)*
   - Inspect `Puzzle_Game` & `NumberMatchStudio`, design standalone `NonogramStudio/` folder mounted at `/games/nonogram/` in `Puzzle_Game`, document 12 modules, rules, schemas, and roadmap (`Architecture.md`, `GameRules.md`, `DataModel.md`, `DevelopmentPlan.md`).
2. **Phase 2 — Nonogram Core Engine** *(Next)*
   - Implement `CellManager`, `BoardManager`, `ClueGenerator`, `ClueValidator`, `PuzzleValidator` (`[]` canonical empty-line rule, `Rows:`/`Columns:` text parser, `[0]` JSON compat normalization).
   - Unit tests for empty lines, full lines, single/multi groups, edge groups, 1-cell gaps, invalid inputs, non-square boards.
3. **Phase 3 — Nonogram Creator**
   - Creator API + responsive editor UI (arbitrary `width x height`, editor-only Undo/Redo, multi-cell click-drag & touch-swipe single-visit painting, live auto clues, level CRUD/copy/preview).
4. **Phase 4 — Nonogram Solver**
   - Implement `PuzzleSolver` & `PuzzleAnalyzer`: valid pattern generator (small/medium with `max_line_patterns`), **DP Line Solver** (large `20x20`/`25x25`), constraint propagation, MCF backtracking, memoization, 4 limits (`max_states`, `timeout_seconds`, `max_solutions`, `max_line_patterns`), 5 statuses, step recording.
5. **Phase 5 — Solver UI**
   - Manual grid / `Rows:`+`Columns:` Text / JSON input modes; zoomed/scrollable clue-border board; 5-status display; `states_explored`, `elapsed_ms`, multiple solution toggle; detailed actionable error messages.
6. **Phase 6 — Nonogram Gameplay**
   - Implement `GameManager` & `ScoreManager`: Play mode with `FILLED` / `EMPTY (X)` / `UNKNOWN` tools, desktop/mobile controls, progress counter, **Puzzle Validation** (default CSP contradiction check) + opt-in **Answer Validation**, multi-solution win check, formula `max(0, Base + Bonus - Penalty)` without duplicate error penalties.
7. **Phase 7 — Hint System & Solution Player**
   - Implement `HintManager` (logical certainty cells only + explanations, never random guesses) and `SolutionPlayer` (`stepNumber`, `technique`, `affectedCells`, `explanation`, `sourceLine`, `isGuess`, `boardStateAfterStep`, Next/Prev/Play/Pause/Reset/Speed).
8. **Phase 8 — Level Management & Portal Integration**
   - Implement `LevelManager` full features (search, difficulty filter, pack categorization, favorites, single & batch JSON import/export).
   - Mount Nonogram at `/games/nonogram/` in `Puzzle_Game/app/main.py` and flip `nonogram` status to `"available"` in `Puzzle_Game/app/registry.py`.
9. **Phase 9 — Full Testing & Performance Benchmarks**
   - Boundary unit tests (`1x1`, all-white, all-black, rectangular, oversized clues, invalid types, no-solution, multi-solution).
   - End-to-end integration tests (`Creator -> Clues -> Save -> Play -> Solver -> SolutionPlayer`).
   - Performance suite across `5x5`, `10x10`, `15x15`, `20x20`, and `25x25` verifying limits prevent hangs and accurately report `SEARCH_LIMIT_REACHED`.
10. **Phase 10 — UI Polish & Final Documentation**
    - Consistent responsive dark theme across desktop & mobile, in-app tutorials/guides, finalize `SolverAlgorithm.md`, `UserGuide.md`, `TestingReport.md`, `README.md`, and complete audit confirming zero mocked logic.

---

## Detailed Checklist for Phase 2 (Next Step)
- [ ] Create `NonogramStudio/__init__.py`, `NonogramStudio/app/__init__.py`, and `NonogramStudio/app/engine/__init__.py`.
- [ ] Implement `CellManager` (`CellState`, state cycle helpers).
- [ ] Implement `BoardManager` (`width x height` dynamic rectangular board, clone, resize, editor Undo/Redo snapshot support).
- [ ] Implement `ClueGenerator` (`generate_row_clues`, `generate_column_clues` emitting `[]` for all-white lines).
- [ ] Implement `ClueValidator` & `PuzzleValidator` (strict `width/height/rows/columns` JSON, `[0]` compat mode -> `[]`, `Rows:`/`Columns:` text parser).
- [ ] Write unit tests in `NonogramStudio/tests/test_engine.py` covering all Phase 2 edge cases and run `pytest`.
