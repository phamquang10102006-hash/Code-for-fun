# Sudoku Studio — Architecture & Integration Design (Phase 1)

## 1. Repository Inspection & Portal Integration Pattern

### Existing Games in `Puzzle_Game`
- `Puzzle_Game/app/main.py` (`create_hub_app()`):
  - Serves the **Game** hub at `/` and `/game`.
  - Mounts `NumberMatchStudio` at `/games/number-match` (`_load_number_match_app()`).
  - Mounts `NonogramStudio` at `/games/nonogram` (`_load_nonogram_app()`).
  - Both sub-apps are mounted **before** the dynamic `/games/{slug}` catch-all handler (`game-coming.html`).
- `Puzzle_Game/app/registry.py` (`GAMES_REGISTRY`):
  - Holds catalog metadata (`GameEntry`) for `number_match`, `nonogram`, and `sudoku`.
  - Currently `sudoku` is registered with `status="in_progress"` and a legacy `9×9` tagline/category (`"Logic Lưới 9×9"`).

### Official Placement & Mounting for `SudokuStudio`
- **Dedicated Directory**: `SudokuStudio/` at the workspace root, parallel to `NumberMatchStudio/` and `NonogramStudio/`.
  - All Sudoku source code stays inside `SudokuStudio/`, never placed directly inside `Puzzle_Game/`.
- **Portal Route**: Mounted in `Puzzle_Game/app/main.py` via `app.mount("/games/sudoku", sudoku_app)` **before** `@app.get("/games/{slug}")`.
- **Standalone Capability**: `SudokuStudio` uses relative static asset links (`static/styles.css`, `static/app.js`) and dynamic `APP_BASE` detection (`window.location.pathname.startsWith("/games/sudoku") ? "/games/sudoku" : ""`) so it works identically both mounted under `Puzzle_Game` and standalone (`uvicorn app.main:app --app-dir SudokuStudio`) for development & isolated testing.
- **Zero Regression Guarantee**: `NumberMatchStudio/` and `NonogramStudio/` remain untouched and independent.

### Planned Directory Layout (Phases 2–10)
```text
Code-for-fun/
├── Puzzle_Game/
│   └── app/
│       ├── main.py              # Mounts /games/number-match, /games/nonogram, and /games/sudoku
│       └── registry.py          # Game cards (updated to "Sudoku Studio" with 4×4, 9×9, 16×16)
├── NumberMatchStudio/           # Existing Number Match Studio (untouched)
├── NonogramStudio/              # Existing Nonogram Studio (untouched)
└── SudokuStudio/                # All Sudoku docs, engine, API, UI, data & tests
    ├── __init__.py
    ├── README.md
    ├── requirements.txt
    ├── docs/
    │   ├── Architecture.md
    │   ├── GameRules.md
    │   ├── DataModel.md
    │   └── DevelopmentPlan.md
    ├── data/
    │   ├── levels/              # Canonical level JSON files (puzzle, solution, metadata)
    │   └── progress/            # Isolated per-level player progress JSON files
    ├── app/
    │   ├── __init__.py
    │   ├── main.py              # FastAPI sub-app (/api/*, /static/*, /)
    │   ├── schemas.py           # Pydantic request/response contracts
    │   ├── engine/              # 13 cleanly separated size-agnostic core modules
    │   │   ├── __init__.py
    │   │   ├── board_config.py  # Dynamic config presets: 4×4 (2×2), 9×9 (3×3), 16×16 (4×4)
    │   │   ├── sudoku_cell.py
    │   │   ├── sudoku_board.py
    │   │   ├── sudoku_validator.py
    │   │   ├── candidate_manager.py
    │   │   ├── sudoku_engine.py
    │   │   ├── sudoku_solver.py
    │   │   ├── difficulty_analyzer.py
    │   │   ├── sudoku_generator.py
    │   │   ├── hint_manager.py
    │   │   ├── solution_player.py
    │   │   ├── score_manager.py
    │   │   ├── level_manager.py # Manages both levels/ and isolated progress/
    │   │   └── game_manager.py
    │   └── static/
    │       ├── index.html       # Integrated Studio UI (Play, Creator, Solver, SolutionPlayer, Guide)
    │       ├── styles.css
    │       └── app.js
    └── tests/
        ├── __init__.py
        ├── conftest.py
        └── ...
```

---

## 2. Size-Agnostic Dynamic Engine Design

No module may hardcode `9`, `3`, or `1–9`:
- Every board, validator, candidate set, solver, generator, hint manager, and UI component consumes a `BoardConfig`:
  - `size` (`int`): grid width & height (`boxRows * boxColumns`).
  - `boxRows` (`int`): rows per box (`2`, `3`, `4`).
  - `boxColumns` (`int`): columns per box (`2`, `3`, `4`).
  - `symbols` (`tuple[str, ...]`): exact ordered valid tokens (`len(symbols) == size`).
- **Official Configurations**:
  - **4×4**: `boxRows=2`, `boxColumns=2`, `symbols=["1","2","3","4"]`
  - **9×9**: `boxRows=3`, `boxColumns=3`, `symbols=["1","2","3","4","5","6","7","8","9"]`
  - **16×16**: `boxRows=4`, `boxColumns=4`, `symbols=["1","2","3","4","5","6","7","8","9","A","B","C","D","E","F","G"]`
- Rollout order: implement shared dynamic architecture cleanly, verify `9×9` first as primary reference, then validate `4×4` and `16×16` uniformly across every module.

---

## 3. Reusable Components & Services

| Source | Reusable Component / Pattern | How `SudokuStudio` Reuses It |
| :--- | :--- | :--- |
| `Puzzle_Game/app/main.py` | `app.mount("/games/...", sub_app)` | Mount `SudokuStudio.app.main:create_app()` at `/games/sudoku` |
| `Puzzle_Game/app/registry.py` | `GameEntry`, `GAMES_REGISTRY` | Update `sudoku` card to **Sudoku Studio** covering `4×4`, `9×9`, `16×16` |
| `NonogramStudio` & `NumberMatchStudio` | Dark-mode theme (`#0b1120`, `#131c31`, `#38bdf8`), `← Trang Game` nav pill, `APP_BASE` JS prefixing, JSON file store, `SolutionPlayer` timeline & spinner UX | Consistent portal visual language & tested FastAPI sub-app architecture |

---

## 4. Thirteen Core Modules & Responsibilities

1. **`SudokuCell`** (`sudoku_cell.py`): Holds `value: str | None`, `is_given: bool`, `candidates: set[str]`, `notes: set[str]`. Enforces immutability of given cells (`INVALID_GIVEN`).
2. **`SudokuBoard`** (`sudoku_board.py`): Dynamic `size × size` grid backed by `BoardConfig`, computes peer units (row, column, `(r // boxRows, c // boxColumns)` box), cloning, serialization to canonical `list[list[str | None]]`.
3. **`SudokuValidator`** (`sudoku_validator.py`): Validates board dimensions, box dimensions, symbols, text/JSON compatibility normalization (`0`/`.`/`""`/`null` -> `null`, `a–g` -> `A–G`), and emits exact issue types (`DUPLICATE_ROW`, `DUPLICATE_COLUMN`, `DUPLICATE_BOX`, `INVALID_SYMBOL`, `INVALID_GIVEN`, `INCOMPLETE_BOARD`, `VALID_COMPLETED_BOARD`). Never flags `null` as an error.
4. **`CandidateManager`** (`candidate_manager.py`): Maintains legal candidates per cell from peer constraints and supports explicit candidate elimination + undo snapshots during backtracking.
5. **`SudokuEngine`** (`sudoku_engine.py`): Coordinates board mutations, given-cell protection, conflict lookup, and completion criteria (all cells filled, zero conflicts, all rows/cols/boxes contain exact symbol permutation).
6. **`SudokuSolver`** (`sudoku_solver.py`): Logic-first CSP solver (`NAKED_SINGLE`, `HIDDEN_SINGLE`, `NAKED_PAIR`, `HIDDEN_PAIR`, `POINTING_PAIR`, `BOX_LINE_REDUCTION`, `X_WING`) + MRV Backtracking with Forward Checking, Undo State, memoization, resource limits (`max_states`, `timeout_seconds`, `max_solutions`), and 5 statuses (`INVALID_INPUT`, `NO_SOLUTION`, `UNIQUE_SOLUTION`, `MULTIPLE_SOLUTIONS`, `SEARCH_LIMIT_REACHED`).
7. **`DifficultyAnalyzer`** (`difficulty_analyzer.py`): Combines per-size empty-cell thresholds AND solver technique complexity + deduction step count + backtracking flag (`easy`, `medium`, `hard`, `expert`).
8. **`SudokuGenerator`** (`sudoku_generator.py`): Generates complete valid grids via randomized CSP solve + rule-preserving grid permutations (band/stack/row/col/symbol shuffles), removes clues while preserving target uniqueness (`hasUniqueSolution`), bounded by resource limits.
9. **`HintManager`** (`hint_manager.py`): Suggests next guaranteed logical cell/value + explanation + technique name without fabricating conclusions when backtracking is required.
10. **`SolutionPlayer`** (`solution_player.py`): Replays real recorded `SolutionStep` records (`stepNumber`, `technique`, `affectedCells`, `explanation`, `candidateChanges`, `valueChanges`, `isGuess`, `isContradiction`, `boardStateAfterStep`) with Next/Prev/Play/Pause/Reset/Speed controls.
11. **`ScoreManager`** (`score_manager.py`): Configurable per size & difficulty using `Score = max(0, Base + NoHintBonus + NoErrorBonus - HintPenalty - ErrorPenalty)` (`100 + 20 + 20 - 5*hints - 2*errors` default), supporting no-score mode.
12. **`LevelManager`** (`level_manager.py`): Separates level definitions (`data/levels/{id}.json`) from player progress (`data/progress/{id}.json`), handles CRUD, copy, search, size/difficulty/favorite filtering, JSON import/export, and stale-progress compatibility detection (`levelUpdatedAt` / `size` / `puzzle` hash).
13. **`GameManager`** (`game_manager.py`): Drives live gameplay for `4×4`, `9×9`, `16×16`: always-on error checking distinguishing **Unique Solution** (rule + answer check) vs **Multiple Solutions / Unconfirmed Answer** (rule + bounded CSP satisfiability check), candidate notes, highlights, progress saving, and win verification.

---

## 5. Technical Risks & Mitigations

1. **`16×16` Search Explosion**: Full pattern enumeration or deep branching on empty/sparse `16×16` puzzles can stall Python.
   - *Mitigation*: Enforce strict `max_states` and `timeout_seconds` in `SudokuSolver` and `SudokuGenerator`, propagate singles/subsets before branching, use bitmask/set peer elimination + MRV, and report `SEARCH_LIMIT_REACHED` honestly instead of hanging or falsely returning `NO_SOLUTION`.
2. **Symmetric `16×16` Text Input Ambiguity**: Tokens `"1"`–`"9"` and `"A"`–`"G"` are all 1 character wide (`"10"` is invalid; `a–g` normalizes to `A–G`).
   - *Mitigation*: Centralize parsing in `SudokuValidator` so Text Input, JSON Parser, Engine, and UI Keyboard share the exact same `symbols` table.
3. **Stale Progress After Level Edit**: Editing a saved level's puzzle/size in Creator could invalidate saved `data/progress/{id}.json`.
   - *Mitigation*: Store `size` and `puzzleSignature` (SHA-256 of canonical puzzle grid) in progress JSON and reset/warn safely when mismatched.
