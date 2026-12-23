# Nonogram Studio — Architecture & Integration Design (Phase 1)

## 1. Current Workspace & `Puzzle_Game` Analysis

### Existing Tech Stack
- **Backend / API**: Python 3.13, FastAPI, Uvicorn, Pydantic.
- **Frontend**: Responsive HTML5 + CSS3 + Vanilla JS (dark theme palette `#0b1120` / `#0f172a` / `#38bdf8`, CSS Grid/Flexbox for desktop & mobile).
- **Persistence**: File-based JSON storage (`data/levels/*.json`) with validation and JSON import/export.
- **Testing**: `pytest` + FastAPI `TestClient`.

### How `Puzzle_Game` & `Number_Match` Are Currently Integrated
- `Puzzle_Game/app/registry.py` (`GAMES_REGISTRY`) registers every game card (`number_match`, `nonogram`, `sudoku`) with thumbnail SVG, status (`available` / `in_progress`), and `launch_url`.
- `Puzzle_Game/app/main.py` (`create_hub_app()`) serves the **Game** portal at `/` and `/game`, and mounts `NumberMatchStudio` directly via `app.mount("/games/number-match", nm_app)`.
- `NumberMatchStudio` uses relative asset paths (`static/styles.css`, `static/app.js`) and `APP_BASE` prefix resolution in JS so it runs seamlessly both mounted under `/games/number-match/` and standalone, showing `← Trang Game` back to `/`.
- Currently `Nonogram` is registered with `status="in_progress"` and hits `/games/{slug}/` -> `game-coming.html`.

---

## 2. Proposed Integration & Location for Nonogram

- **Folder Location**: Dedicated root folder `NonogramStudio/` (mirroring `NumberMatchStudio/` so every game stays cleanly modular in its own folder).
- **Portal Route Integration**: Mounted into `Puzzle_Game/app/main.py` via `app.mount("/games/nonogram", nonogram_app)` **before** the dynamic `/games/{slug}` catch-all route, so clicking Nonogram in `Puzzle_Game` opens `/games/nonogram/` seamlessly (with `← Trang Game` back to `/`), just like `NumberMatchStudio`.
- **Planned Directory Layout** (Phases 2–10):
  ```text
  Code-for-fun/
  ├── Puzzle_Game/
  │   └── app/
  │       ├── main.py              # Mounts /games/number-match and /games/nonogram
  │       └── registry.py          # Game cards & statuses
  ├── NumberMatchStudio/           # Existing Number Match game & docs
  └── NonogramStudio/              # All Nonogram docs, implementation, levels & tests
      ├── __init__.py
      ├── README.md
      ├── requirements.txt
      ├── docs/                    # Architecture, GameRules, DataModel, DevelopmentPlan, ...
      ├── data/
      │   └── levels/              # Built-in & custom JSON levels
      ├── app/
      │   ├── __init__.py
      │   ├── main.py              # FastAPI sub-app (/api/*, /static/*, /)
      │   ├── schemas.py           # Pydantic request/response contracts
      │   ├── engine/              # 12 cleanly separated core modules
      │   │   ├── __init__.py
      │   │   ├── board_manager.py
      │   │   ├── cell_manager.py
      │   │   ├── clue_generator.py
      │   │   ├── clue_validator.py
      │   │   ├── puzzle_validator.py
      │   │   ├── puzzle_solver.py
      │   │   ├── puzzle_analyzer.py
      │   │   ├── hint_manager.py
      │   │   ├── level_manager.py
      │   │   ├── score_manager.py
      │   │   ├── game_manager.py
      │   │   └── solution_player.py
      │   └── static/
      │       ├── index.html       # Integrated Nonogram Studio UI (Creator, Solver, Play)
      │       ├── styles.css
      │       └── app.js
      └── tests/
          ├── __init__.py
          ├── conftest.py
          └── ...
  ```
- **Zero Regression Guarantee**: `NumberMatchStudio/` and `Sudoku` (`/games/sudoku/`) remain completely untouched.

---

## 3. Reusable Components & Services

| Source | Reusable Component / Pattern | How Nonogram Reuses It |
| :--- | :--- | :--- |
| `Puzzle_Game/app/registry.py` | `GameEntry`, `GAMES_REGISTRY` | Update `nonogram` entry to `status="available"`, `status_label="Đã có"` in UI launch phase |
| `Puzzle_Game/app/main.py` | `app.mount("/games/...", sub_app)` | Mount Nonogram sub-app at `/games/nonogram` alongside `/games/number-match` |
| `Puzzle_Game/app/static/styles.css` | Color palette, `.topbar`, `.back-btn`, `.pill`, responsive breakpoints | Consistent look-and-feel and `← Trang Game` navigation |
| `NumberMatchStudio` patterns | JSON level file store, `APP_BASE`, spinner loading indicator, timeline step replay UI | Proven UI/API architecture adapted cleanly to Nonogram |

---

## 4. Twelve Core Modules & Responsibilities

1. **`CellManager`** (`cell_manager.py`): `CellState` enum (`UNKNOWN`, `FILLED`, `EMPTY`), valid transitions, symbol serialization (`.` / `#` / `X`), paint-stroke de-duplication helper.
2. **`BoardManager`** (`board_manager.py`): Dynamic `height x width` rectangular grid (`1x1` up to `25x25`+), cloning, row/column slicing, resize, undo/redo editor snapshots (editor-only).
3. **`ClueGenerator`** (`clue_generator.py`): Computes canonical `[]`-normalized row and column clues from a filled board.
4. **`ClueValidator`** (`clue_validator.py`): Validates clue lists against line lengths (non-negative ints `>= 1`, sum + gaps `<= length`, rejects `[0]` in strict JSON or normalizes in compat mode).
5. **`PuzzleValidator`** (`puzzle_validator.py`): Parses & validates Text (`Rows:` / `Columns:`) and JSON (`{width, height, rows, columns}`) inputs; enforces cross-dimensional consistency (e.g., total filled cells in rows == total filled cells in columns).
6. **`PuzzleSolver`** (`puzzle_solver.py`): Hybrid solver combining valid-pattern enumeration (small/medium with `max_line_patterns`), **Dynamic Programming Line Solver** (large `20x20` / `25x25`), constraint propagation, Most-Constrained-First backtracking, memoization, resource limits (`max_states`, `timeout_seconds`, `max_solutions`, `max_line_patterns`), and step trace capture.
7. **`PuzzleAnalyzer`** (`puzzle_analyzer.py`): Classifies solvability into exact 5 states (`INVALID_INPUT`, `NO_SOLUTION`, `UNIQUE_SOLUTION`, `MULTIPLE_SOLUTIONS`, `SEARCH_LIMIT_REACHED`), computes logical certainty cells (intersection across solutions or deterministic propagation), and line-solveability ratio.
8. **`HintManager`** (`hint_manager.py`): Produces strictly logically sound hints (never random answer picks) with technique & explanation (`FULL_LINE`, `OVERLAP`, `CROSS_REFERENCE`, or proven intersection cell).
9. **`ScoreManager`** (`score_manager.py`): Pure configurable scoring engine (`max(0, Base + Bonus - Penalty)`), duplicate-error protection, no-score mode support.
10. **`GameManager`** (`game_manager.py`): Manages live play session, progress count, **Puzzle Validation** (default CSP solvability check) vs opt-in **Answer Validation**, contradiction tracking without duplicate penalties, and multi-solution win verification.
11. **`LevelManager`** (`level_manager.py`): Persistent JSON CRUD, copy, search, difficulty filter, collection/pack categorization, favorite flag, single & batch JSON import/export.
12. **`SolutionPlayer`** (`solution_player.py`): Replays actual solver reasoning steps (`stepNumber`, `technique`, `affectedCells`, `explanation`, `sourceLine`, `isGuess`, `boardStateAfterStep`) with Next/Prev/Play/Pause/Reset/Speed controls.

---

## 5. Architecture & Data Flow Diagram

```mermaid
flowchart TD
    Portal["Puzzle_Game Portal (/)"] -->|"Click Nonogram"| SubApp["FastAPI Sub-App (/games/nonogram/)"]
    SubApp --> UI["Nonogram Studio UI (Creator / Solver / Play)"]
    UI -->|"/api/levels*"| LM["LevelManager (JSON Storage)"]
    UI -->|"/api/creator/*"| CG["ClueGenerator + ClueValidator + BoardManager"]
    UI -->|"/api/solver/*"| PV["PuzzleValidator (Text / JSON)"]
    PV --> PS["PuzzleSolver (DP Line Solver + Patterns + CSP Backtracking)"]
    PS --> PA["PuzzleAnalyzer (5 Statuses + Certainty Cells)"]
    PS --> SP["SolutionPlayer (Logical Reasoning Steps)"]
    UI -->|"/api/play/*"| GM["GameManager (Puzzle vs Answer Validation)"]
    GM --> PS
    GM --> HM["HintManager (Logical Deduction + Explanation)"]
    GM --> SM["ScoreManager (Configurable Base + Bonus - Penalty)"]
```

---

## 6. Files to Create / Edit Across Upcoming Phases

- **Phase 2 (Engine)**: Create `NonogramStudio/__init__.py`, `NonogramStudio/app/__init__.py`, `NonogramStudio/app/engine/*.py`, `NonogramStudio/tests/test_engine.py`.
- **Phase 3 (Creator + API)**: Create `NonogramStudio/app/schemas.py`, `NonogramStudio/app/main.py`, Creator endpoints, multi-cell pointer drag/swipe painting, live auto clues, uniqueness check.
- **Phase 4–5 (Solver + Solver UI)**: Complete DP Line Solver + Pattern Solver + 5-status classifier + Solver UI in `NonogramStudio/app/static/` (`APP_BASE` + `← Trang Game` back link).
- **Phase 6–7 (Gameplay + Hint + SolutionPlayer)**: Live Play mode (`GameManager`, Puzzle Validation vs Answer Validation, `ScoreManager`), `HintManager`, `SolutionPlayer`.
- **Phase 8–10 (Level Management, Integration, Testing, Docs)**: Enable `status="available"` in `Puzzle_Game/app/registry.py`, mount `/games/nonogram` in `Puzzle_Game/app/main.py`, add full performance benchmarks (`5x5`..`25x25`), and finalize docs (`NonogramStudio/README.md`, `SolverAlgorithm.md`, `UserGuide.md`, `TestingReport.md`).
