# Minesweeper Studio — Architecture & Integration Design (Phase 1)

## 1. Repository Placement & Portal Integration
- **Studio Location**: `MinesweeperStudio/` at workspace root, parallel to `Puzzle_Game/`, `NumberMatchStudio/`, `NonogramStudio/`, and `SudokuStudio/`.
- **Portal Route**: Mounted inside `Puzzle_Game/app/main.py` via `app.mount("/games/minesweeper", ms_app)` strictly **before** the dynamic `/games/{slug}` catch-all route.
- **Registry Card**: Registered in `Puzzle_Game/app/registry.py` (`GAMES_REGISTRY`) with thumbnail `/static/images/minesweeper.svg` and `launch_url="/games/minesweeper/"`.
- **Dual Execution**: Uses relative static paths (`static/styles.css`, `static/app.js`) and `APP_BASE` prefix resolution (`window.location.pathname.startsWith("/games/minesweeper") ? "/games/minesweeper" : ""`), allowing identical behavior both mounted inside `Puzzle_Game` and running standalone (`uvicorn app.main:app` in `MinesweeperStudio/`).

## 2. Planned Directory Layout (Phases 1–10)
```text
MinesweeperStudio/
├── __init__.py
├── README.md
├── requirements.txt
├── docs/
│   ├── Architecture.md
│   ├── GameRules.md
│   ├── DataModel.md
│   └── DevelopmentPlan.md
├── data/
│   ├── levels/              # Canonical level definitions (Phase 4 & 8)
│   ├── progress/            # Isolated per-level player progress (Phase 8)
│   ├── history.json         # Completed game history (Phase 8)
│   └── statistics.json      # Player summary statistics (Phase 8)
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI sub-app (/api/health, /, /static/*)
│   ├── schemas.py           # Pydantic API contracts (Phase 2+)
│   ├── engine/              # UI-free core engine, solver, analyzer & managers (Phase 2+)
│   │   └── __init__.py
│   └── static/
│       ├── index.html       # Foundation shell (Phase 1) -> Play/Creator/Solver/Player/Guide
│       ├── styles.css
│       └── app.js
└── tests/
    ├── __init__.py
    ├── conftest.py
    └── test_foundation.py   # Phase 1 foundation & integration tests
```

## 3. Strict Module Boundaries (Global Requirements)
- **Engine vs UI**: All game rules (`Reveal`, `Flood Fill`, `First Click Safety`, `Flag`/`Question`, `Win/Lose`) live in Python engine modules; JS handles rendering and API calls only.
- **First-Click Safety Policy (Confirmed Post-Phase 2)**:
  1. **Random / Seeded Free Play** (`mine_positions=None`): defaults to `SAFE_ZERO_REGION` and generates mines **after** the first click.
  2. **Fixed Published Level** (`mine_positions` from authored level, default `allow_first_click_relocation=False`): **never** mutates published `minePositions` and **never** silently downgrades `SAFE_ZERO_REGION` to `SAFE_CELL`; requires a pre-defined safe `startCell` or equivalent explicit start mechanism (Phase 4/8).
  3. **Remix / Sandbox**: may relocate mines on first click **only** when explicitly configured with `allow_first_click_relocation=True`.
- **Ground-Truth Isolation**: Public `get_state()` exposes adjacent counts (`0..8`) only for `revealedCells`, returning `null` for all unrevealed cells and omitting `minePositions` while `READY`, `PLAYING`, or `PAUSED`. Solver, Probability Analyzer, and Hint Engine **never** read internal ground-truth during active gameplay.
- **Zero Regression**: `NumberMatchStudio/`, `NonogramStudio/`, and `SudokuStudio/` remain completely untouched.
