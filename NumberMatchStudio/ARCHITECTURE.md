# Number Match Studio — Architecture & Design (Phase 1)

## 1. Tech Stack & Workspace Alignment
- **Backend**: Python 3.13 + FastAPI + Uvicorn + Pydantic (matching the existing web stack in `COOP-CODE/python`, without touching or modifying any existing workspace folders `C/`, `C++/`, `C#/`, `Python/`, `Java/`, `Run/`, `COOP-CODE/`).
- **Frontend**: Responsive HTML5 + CSS3 + Vanilla JS (`index.html`, `styles.css`, `app.js`) designed for both desktop and mobile viewports.
- **Persistence**: File-based JSON storage for levels in `NumberMatchStudio/data/levels/` (no external database required; easy export/import JSON).
- **Testing**: `pytest` + `httpx`/`FastAPI TestClient`.

## 2. Core Game Rules & Edge Cases
1. **Pair Match (`PairValidator`)**:
   - `is_valid_pair(a, b)` is `True` iff `1 <= a, b <= 9` and `(a == b or a + b == 10)`.
2. **Connection Paths (`ConnectionValidator`)**:
   - Distinct occupied cells `(r1, c1)` and `(r2, c2)` can connect along:
     - `horizontal`: same row, all intermediate cells empty (`None`).
     - `vertical`: same column, all intermediate cells empty.
     - `diagonal_lr`: `r2 - r1 == c2 - c1`, all intermediate diagonal cells empty.
     - `diagonal_rl`: `r2 - r1 == -(c2 - c1)`, all intermediate diagonal cells empty.
     - `wrap_around`: in row-major reading order (`r * cols + c`), every cell strictly between the two positions is empty (`r1 != r2`).
   - Matching through non-empty cells is forbidden.
3. **Pair Removal & Empty Row Collapse (`BoardManager`)**:
   - Selecting a valid connected pair replaces both cells with `None`.
   - **Empty Row Collapse**: After removal, any row in which **all** cells are `None` (completely empty) is removed immediately, bringing rows above and below closer together.
4. **Add Numbers (`NumberAppender`)**:
   - Allowed only while `adds_used < max_adds` and at least 1 number remains on the board.
   - **Extraction Order**: Traverse from **bottom row to top row**, and within each row **from left to right**, ignoring `None`. Example:
     ```text
     2 . 3
     1 . 4
     ```
     produces sequence `1, 4, 2, 3` (`1423`).
   - **Placement Position**: Locate the **last remaining number** `(last_r, last_c)` in normal top-to-bottom, left-to-right reading order. Start filling from `(last_r, last_c + 1)` into existing trailing empty cells on `last_r`, appending new rows of width `cols` at the bottom as needed.
5. **Gameplay Constraints & Helpers**:
   - No Undo action during active gameplay (history navigation belongs only to `SolutionPlayer`).
   - `HintManager` highlights a valid pair (with configurable max hints and score penalty) or recommends using Add Numbers if no pairs exist and adds remain.
   - No time limit.
   - `ScoreManager` computes points per move, row clear, completion, and hint penalty from each level's `ScoringConfig`.

## 3. Separated Module Architecture (`app/engine/`)
- `board_manager.py` — `BoardManager`: Grid state, parsing from grid/text/JSON, deep cloning, empty-row collapse, coordinate & bounds validation.
- `pair_validator.py` — `PairValidator`: Value rule validation (`a == b` or `a + b == 10`) and human-readable match reasons.
- `connection_validator.py` — `ConnectionValidator`: Directional line-of-sight & wrap-around path verification.
- `pair_finder.py` — `PairFinder`: Enumerates all valid pairs on a board using $O(R \cdot C)$ directional ray scanning + wrap-around check.
- `number_appender.py` — `NumberAppender`: Bottom-to-top extraction and after-last-number appending with limit checks.
- `score_manager.py` — `ScoreManager`: Per-level configurable scoring formulas (`standard`, `flat`, `custom_weighted`), bonuses, and hint penalties.
- `hint_manager.py` — `HintManager`: Hint quota tracking, pair selection, score penalty, and add-number recommendation.
- `level_manager.py` — `LevelManager`: Level schema validation, CRUD, copy, JSON import/export, and default sample levels.
- `puzzle_solver.py` — `PuzzleSolver`: Backtracking + DFS + Memoization + State Hashing + Parity/Bound Pruning + resource limits (`max_states`, `timeout_seconds`), distinguishing proven unsolvable vs search-limit-reached, supporting `fewest_adds`, `fewest_moves`, `highest_score`, and `first_found`.
- `solution_player.py` — `SolutionPlayer`: Replay session over solver step history (`next`, `prev`, `jump`, `reset`) without adding Undo to live play.

## 4. Solver State & Resource-Limit Contract
- Search state key: `(canonical_rows_tuple, adds_used)`.
- Track `states_explored`, `elapsed_ms`, `limit_hit` (`None | "max_states" | "timeout"`), and `status`:
  - `"solved"`: Winning sequence found; guarantees optimality when `limit_hit is None` (or reports best found within limit).
  - `"unsolvable"`: Search space exhausted (`limit_hit is None`) with no valid winning sequence.
  - `"limit_reached"`: Stopped due to `max_states` or `timeout_seconds`; explicitly reports that solvability could not be proven or disproven within limits.
