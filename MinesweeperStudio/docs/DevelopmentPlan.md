# Minesweeper Studio — 10-Phase Implementation Plan

1. **Phase 1 — Architecture and Integration Foundation** *(Completed)*
   - Create `MinesweeperStudio/` parallel to existing Studios, minimal FastAPI app (`/`, `/api/health`, `/static/*`), frontend shell with `APP_BASE` and `← Trang Game`, Hub mount at `/games/minesweeper/` before `/games/{slug}`, Hub registry card + SVG thumbnail, and Phase 1 docs + tests.
2. **Phase 2 — Core Game Engine** *(Completed)*
   - `BoardModel`, `MinePlacement`, `NeighborCalculation`, `RevealCell`, `FloodFill`, `Flag`/`QuestionMark` (`questionMarkEnabled`), `FirstClickSafety` (Random `SAFE_ZERO_REGION` vs Fixed `allow_first_click_relocation=False` vs Remix `True`), `Win/Lose` detection, strict ground-truth isolation (`get_state()` masks unrevealed cells as `null`), unit tests.
3. **Phase 3 — Gameplay UI & Game Flow** *(Completed)*
   - Backend `GameSessionManager` + Pydantic schemas (`/api/presets`, `/api/play/new`, `/{id}`, `/reveal`, `/mark`, `/chord`, `/settings`, `/pause`, `/resume`, `/restart`), Desktop & mobile controls, Question Mark setting toggle, Timer, Mine Counter, Difficulties + Custom, Pause/Resume/Restart, Win/Lose screens without `ErrorPenalty` or ground-truth leakage.
4. **Phase 4 — Creator and Board Generator** *(Completed)*
   - Interactive Board Editor (click & drag mine toggle, `startCell`), `BoardGenerator` (`CLASSIC_RANDOM` & zero-guess `LOGIC_SOLVABLE` with seed, `max_attempts`, `timeout_seconds`), `CreatorValidator` & `CreatorStorage` (`data/levels/`), Preview in `fixed`/`remix` modes, concurrent `GameplaySessionManager` protection.
5. **Phase 5 — Basic and Advanced Solver** *(Completed)*
   - `MinesweeperSolver` (`solver.py`) & `POST /api/solver/analyze`, zero ground-truth access, `trustPlayerFlags=false` default + opt-in warning/attribution, Tier 1 Basic + Tier 2 Subset/Overlapping/Constraint Propagation + Tier 3 MineCount + Tier 4 Component Decomposition & bounded Backtracking, all 8 `SolverStatus` values, rich `SolutionStep` trace, integrated into `BoardGenerator` (`LOGIC_SOLVABLE`).
6. **Phase 6 — Probability Analyzer** *(Completed)*
   - `ProbabilityAnalyzer` (`probability_analyzer.py`) integrating Phase 5 Solver reductions, per-component backtracking configuration histograms + exact DP global mine-budget convolution + symmetrical non-frontier binomial combinatorics (`EXACT` / bounded sampling `ESTIMATED` / `UNAVAILABLE`), resource caps, strict zero ground-truth access, and extended `/api/solver/analyze` API contract.
7. **Phase 7 — Hint and Solution Player** *(Completed)*
   - `HintManager` (`hint_manager.py`: 5 hint types, `trustPlayerFlags=false` default, `POST /api/play/{id}/hint`, deduplicated `hintPenalty = 5`, zero Auto Apply, zero ground-truth access), active Solver UI tab (`#view-solver`) with Probability Visualization (`EXACT` / `ESTIMATED` / `UNAVAILABLE` + legend), non-mutating `SolutionPlayer` (`Restart/Prev/Play/Pause/Next/Speed`), and `AbortController` request cancellation across view/board changes.
8. **Phase 8 — Level Manager, Progress and Score** *(Completed)*
   - `ScoreManager` (Classic Mode `Score = max(0, Base + CompletionBonus + EfficiencyBonus - HintPenalty)`, zero `ErrorPenalty`, server-only), `ProgressManager` & `StatisticsManager` (`data/progress/{player_progress,history,statistics}.json` with atomic write & corruption recovery), `LevelManager` (Presets, Custom Levels CRUD, Creator Maps protection), `DifficultyAnalyzer`, and Phase 8 UI tab.
9. **Phase 9 — Testing, Performance and Reliability**
   - Full unit, probability brute-force cross-check, ground-truth isolation, mobile, memory, and performance verification.
10. **Phase 10 — Final Integration, Polish and Documentation**
    - Flip registry status to `"available"`, final UI polish, end-to-end guides, and zero-regression verification across all 4 Studios and `Puzzle_Game`.
