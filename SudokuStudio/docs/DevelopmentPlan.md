# Sudoku Studio — 10-Phase Development Plan (Synchronized)

All 10 phases are aligned with **SUDOKU STUDIO — FINAL ARCHITECTURE DECISIONS** so zero specification conflicts remain across phases.

## Phase Overview

1. **Phase 1 — Architecture & Specification Sync** *(Completed in this phase)*
   - Inspect `Puzzle_Game`, `NumberMatchStudio`, and `NonogramStudio` mounting & registry integration.
   - Finalize `SudokuStudio/` location (mounted at `/games/sudoku/` in `Puzzle_Game`), canonical `grid: list[list[str | None]]` (`null` for empty cells, `1–4` / `1–9` / `1–9,A–G`), dual validation modes (`Unique Solution` vs `Multiple Solutions / Unconfirmed`), default `ScoreManager` formula, isolated `data/progress/` persistence, and `Puzzle_Game/app/registry.py` card plan.
   - Author `Architecture.md`, `GameRules.md`, `DataModel.md`, `DevelopmentPlan.md` and synchronize `request/sudoku.txt`.

2. **Phase 2 — Size-Agnostic Sudoku Engine** *(Next)*
   - Implement `BoardConfig` (`4×4`, `9×9`, `16×16`), `SudokuCell`, `SudokuBoard`, `SudokuValidator`, `CandidateManager`, and `SudokuEngine`.
   - Enforce `null` canonical empty cells (with input compat parser converting `0`, `.`, `""`, `null` -> `null` and `a–g` -> `A–G` for `16×16`).
   - Implement all 7 validation statuses (`DUPLICATE_ROW`, `DUPLICATE_COLUMN`, `DUPLICATE_BOX`, `INVALID_SYMBOL`, `INVALID_GIVEN`, `INCOMPLETE_BOARD`, `VALID_COMPLETED_BOARD`).
   - Unit tests across `4×4`, `9×9`, and `16×16` (all edge cases, zero UI code in Engine).

3. **Phase 3 — Sudoku Creator & Difficulty Analyzer**
   - Build Creator UI + API (`4×4`, `9×9`, `16×16` dynamic grid & keyboard, given-cell locking, valid board generation via rule-preserving transforms, verified unique clue carving, difficulty selector, CRUD/copy/JSON Import & Export).
   - Implement `SudokuGenerator` & `DifficultyAnalyzer` (combining size-specific empty-cell thresholds + required Solver techniques).
   - Automated multi-size generation tests (`4×4`, `9×9`, `16×16`).

4. **Phase 4 — Sudoku Solver (Logic + MRV Backtracking)**
   - Implement `SudokuSolver` across `4×4`, `9×9`, `16×16`:
     - Logic techniques first: `NAKED_SINGLE`, `HIDDEN_SINGLE`, `NAKED_PAIR`, `HIDDEN_PAIR`, `POINTING_PAIR`, `BOX_LINE_REDUCTION`, `X_WING`.
     - MRV Backtracking + Forward Checking + Undo State + Memoization + `max_states` / `timeout_seconds` / `max_solutions`.
     - Distinguish `INVALID_INPUT`, `NO_SOLUTION`, `UNIQUE_SOLUTION`, `MULTIPLE_SOLUTIONS`, `SEARCH_LIMIT_REACHED`.
     - Record real `SolutionStep` trace distinguishing deterministic deductions from `BACKTRACKING_GUESS` & `BACKTRACKING_CONTRADICTION`.

5. **Phase 5 — Solver UI**
   - Build Solver view inside `SudokuStudio`: size selector (`4×4`, `9×9`, `16×16`), Interactive Grid / Text (`0` or `.` -> `null`, `1–9`/`A–G`) / Canonical JSON (`null` empty cells) input modes, non-blocking loading spinner, 5-status summary, execution stats, and step trace inspection.

6. **Phase 6 — Sudoku Gameplay & Dual Error Validation**
   - Build `GameManager` & Play UI for `4×4`, `9×9`, `16×16` (mouse/touch/keyboard input, dynamic symbol pad, Candidate Notes toggle, row/col/box & same-symbol highlights, given vs player styling, progress bar, always-on error checking).
   - Enforce **Unique Solution** (rule + answer check) vs **Multiple Solutions / Unconfirmed Answer** (rule + bounded CSP satisfiability check without storing full solution set in RAM), never flagging empty cells or candidate notes as errors, and strict sudoku-permutation completion check.

7. **Phase 7 — Hint System & Solution Player**
   - Implement `HintManager` (logical certainty cells first with symbol + technique + explanation, never fabricating non-deterministic conclusions) and `SolutionPlayer` (`Next`, `Prev`, `Play`, `Pause`, `Reset`, speed slider, before/after candidate diffs, step focus highlights).

8. **Phase 8 — Level Management, ScoreManager & Progress Persistence**
   - Implement `ScoreManager` (`Score = max(0, Base + NoHintBonus + NoErrorBonus - HintPenalty - ErrorPenalty)` with `100 / 20 / 20 / 5 / 2` defaults, configurable per size & difficulty, plus no-score mode).
   - Implement `LevelManager` full search/size/difficulty/favorite filters, CRUD, history/progress persistence under `data/progress/{level_id}.json` (`playerGrid`, `notes`, `elapsedSeconds`, `hintsUsed`, `errors`, `completed`, `score`, `puzzleSignature` mismatch detection).

9. **Phase 9 — Comprehensive Testing & `16×16` Optimization**
   - Full unit & E2E integration tests across `4×4`, `9×9`, `16×16`, performance profiling (especially `16×16` timeout/state bounds, abort/limit handling, zero infinite loops), and cross-app regression verification (`NumberMatchStudio`, `NonogramStudio`, `Puzzle_Game`).

10. **Phase 10 — Final Integration, Polish & Registry Launch**
    - Mount `SudokuStudio` at `/games/sudoku/` in `Puzzle_Game/app/main.py` before `/games/{slug}`.
    - Update `sudoku` card in `Puzzle_Game/app/registry.py` (`display_name="Sudoku Studio"`, `status="available"`, updated `4×4`, `9×9`, `16×16` description).
    - Polish responsive layout, in-app guide, `README.md`, technical docs, and run full `pytest` verification across all repos.

---

## Next Step Checklist (Phase 2 — Upon User Approval)
- [ ] Initialize `SudokuStudio/__init__.py`, `SudokuStudio/app/__init__.py`, `SudokuStudio/app/engine/__init__.py`.
- [ ] Implement `BoardConfig` presets (`4×4`, `9×9`, `16×16` with `1–9, A–G`).
- [ ] Implement `SudokuCell`, `SudokuBoard`, `SudokuValidator`, `CandidateManager`, `SudokuEngine`.
- [ ] Write & run unit tests covering empty/complete boards, duplicate row/col/box, invalid symbols, given-cell protection, and multi-size compatibility.
