# Minesweeper Studio — Architecture & Integration Design

## 1. Repository Placement & Portal Integration
- **Studio Location:** `MinesweeperStudio/` at workspace root, parallel to `Puzzle_Game/`, `NumberMatchStudio/`, `NonogramStudio/`, and `SudokuStudio/`.
- **Portal Route:** Mounted inside [Puzzle_Game/app/main.py](file:///C:/Users/ASUS/OneDrive/Desktop/Code-for-fun/Puzzle_Game/app/main.py) via `app.mount("/games/minesweeper", ms_app)` strictly **before** the dynamic `/games/{slug}` catch-all route.
- **Registry Card:** Registered in [Puzzle_Game/app/registry.py](file:///C:/Users/ASUS/OneDrive/Desktop/Code-for-fun/Puzzle_Game/app/registry.py) (`GAMES_REGISTRY`) with `status="available"`, thumbnail `/static/images/minesweeper.svg`, and `launch_url="/games/minesweeper/"`.
- **Dual Execution:** Uses relative static asset paths (`static/styles.css`, `static/app.js`) and frontend prefix detection (`APP_BASE = window.location.pathname.startsWith("/games/minesweeper") ? "/games/minesweeper" : ""`), allowing identical execution both standalone and mounted under `/games/minesweeper/`.

## 2. Actual Directory Layout
```text
MinesweeperStudio/
├── __init__.py
├── README.md
├── requirements.txt
├── docs/
│   ├── Architecture.md
│   ├── DataModel.md
│   ├── DevelopmentPlan.md
│   └── GameRules.md
├── data/                              # Respects MINESWEEPER_DATA_DIR when set
│   ├── levels/                        # Creator maps stored by CreatorStorage
│   ├── custom_levels/                 # Custom levels managed by LevelManager
│   └── progress/
│       ├── player_progress.json       # Totals, completedLevels, activeGames recovery store
│       ├── history.json               # Append-only completed games (idempotent by sessionId)
│       └── statistics.json            # Derived statistics recomputed from history.json
├── app/
│   ├── __init__.py
│   ├── main.py                        # FastAPI app (/ , /api/health, Gameplay, Creator, Solver, Stats, Integrity)
│   ├── schemas.py                     # Pydantic v2 request schemas with extra="forbid"
│   ├── engine/
│   │   ├── __init__.py
│   │   ├── board_model.py             # BoardModel, DifficultyPreset, FirstClickMode, GameStatus, MarkState
│   │   ├── game_engine.py             # Core gameplay engine & validated internal recovery snapshots
│   │   ├── board_generator.py         # CLASSIC_RANDOM & zero-guess LOGIC_SOLVABLE board generator
│   │   ├── creator_manager.py         # Creator board validation & CreatorStorage (data/levels/)
│   │   ├── solver.py                  # Ground-truth-free MinesweeperSolver (Tier 1–4 + step trace)
│   │   ├── probability_analyzer.py    # Component enumeration + DP global mine budget + non-frontier odds
│   │   ├── hint_manager.py            # Non-auto-apply HintManager + deduplicated penalty signatures
│   │   ├── score_manager.py           # Server-side Classic Mode ScoreManager
│   │   ├── level_manager.py           # Built-ins, Custom Levels CRUD, Import/Export & Creator protection
│   │   ├── difficulty_analyzer.py     # Multi-factor algorithmic & empirical difficulty evaluation
│   │   ├── persistence_utils.py       # atomic_write_json, safe_read_json, file locks, puzzleSignature
│   │   ├── progress_and_stats.py      # ProgressManager & StatisticsManager + Integrity & Backup/Restore
│   │   └── session_manager.py         # Thread-safe GameplaySessionManager + timer & lazy disk recovery
│   └── static/
│       ├── index.html                 # Play / Creator / Solver & Probability / Stats & Levels / Guide
│       ├── styles.css
│       └── app.js
└── tests/
    ├── __init__.py
    ├── conftest.py                    # Sets isolated MINESWEEPER_DATA_DIR per test
    ├── test_foundation.py
    ├── test_engine.py
    ├── test_gameplay_api.py
    ├── test_creator_and_generator.py
    ├── test_solver.py
    ├── test_probability_analyzer.py
    ├── test_hint_and_player.py
    ├── test_phase8_scoring_progress_levels.py
    └── test_phase9_recovery_import_hardening.py
```

## 3. Core Architectural Invariants
- **Engine vs UI:** Game rules, scoring, validation, solver deductions, probabilities, and persistence live in `app/engine/`; `app/static/app.js` handles rendering, escaped DOM formatting (`escapeHtml`), AbortController cancellation, and API requests only.
- **First-Click Safety Policy:**
  1. **Random / Seeded Free Play** (`mine_positions=None`): defaults to `SAFE_ZERO_REGION`, generating mines after the first reveal.
  2. **Fixed Published Level** (`allow_first_click_relocation=False`): never mutates published `minePositions` and never silently downgrades `SAFE_ZERO_REGION` to `SAFE_CELL`; requires a pre-defined safe `startCell`.
  3. **Remix / Sandbox**: relocates mines only when explicitly configured with `allow_first_click_relocation=True`.
- **Ground-Truth Isolation:** Public `get_state()`, `/api/progress` (`_sanitize_active_entry`), `DifficultyAnalyzer` on live sessions, `MinesweeperSolver`, `ProbabilityAnalyzer`, and `HintManager` never expose or read hidden `minePositions` while a game is `READY`, `PLAYING`, or `PAUSED`.
- **Locking & Transactional Persistence:** Multi-file operations (`record_completed_game`, `abandon_active_session`, `verify_and_repair_integrity`, `create_backup`, `restore_backup`) acquire file locks in canonical `(history, progress, statistics)` order with atomic temp-file replacement (`atomic_write_json` + Windows `PermissionError` retry) and backup rollback on failure.
- **Zero Regression:** `NumberMatchStudio/`, `NonogramStudio/`, and `SudokuStudio/` remain untouched.
