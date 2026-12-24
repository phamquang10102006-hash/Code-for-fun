# Minesweeper Studio — Game Rules & Functional Specification

## 1. Standard Difficulties (`width` = Columns, `height` = Rows)
| Difficulty | Width | Height | Mine Count | Par Target (Scoring) |
| :--- | :---: | :---: | :---: | :---: |
| Beginner | 9 | 9 | 10 | 90s |
| Intermediate | 16 | 16 | 40 | 240s |
| Expert | 30 | 16 | 99 | 480s |
| Custom | 1–60 | 1–50 | 0..`W*H-1` | 180s (base rule) |

## 2. Board Rules & Question Mark Mode
- Unrevealed cell marking:
  - **Default (`questionMarkEnabled = false`):** `Unmarked ↔ Flagged`.
  - **Question Mark Mode (`questionMarkEnabled = true`):** `Unmarked → Flagged → Question → Unmarked`.
- `Question` (`?`) does **not** count as `Flag` and does **not** change `remainingMineCounter = mineCount - len(flaggedCells)`.
- Revealed cells show `1–8` adjacent mines, or `0` expanding connected safe cells via Flood Fill (stopping cleanly at flagged cells).
- First Click Safety:
  - **Random / Seeded Free Play:** defaults to `SAFE_ZERO_REGION` (3×3 neighborhood kept mine-free when mathematically feasible; falls back to `SAFE_CELL` only when mine density leaves no 0-neighbor region).
  - **Fixed Published Level (`allow_first_click_relocation=False`):** preserves `minePositions` strictly; authored published levels validate a safe `startCell`.
  - **Remix / Sandbox (`allow_first_click_relocation=True`):** relocates mines consistently when explicitly enabled.
- Win / Lose (`Classic Mode`):
  - Revealing a mine ends the game immediately as `LOST` with zero `ErrorPenalty`.
  - Revealing all non-mine cells transitions the game to `WON`; flags do not need to match every mine.
  - Chording reveals all unflagged neighbors of a revealed numbered cell when surrounding `flaggedCells` count equals its number.

## 3. Creator & Board Generator
- Supports click-and-drag mine painting/erasing and selecting `startCell`.
- Generation modes: `CLASSIC_RANDOM` and `LOGIC_SOLVABLE` (verified zero-guess from `startCell` via `MinesweeperSolver` without relying on guesses or probabilities), bounded by `max_attempts` and `timeout_seconds`, reproducible via `seed`.
- Creator Maps saved with `published=True` are protected (`403 Forbidden`) against silent overwrite or deletion unless `overwritePublished=True` is explicitly passed.

## 4. Solver, Probability Analyzer & Hint Policy
- **Ground-Truth Prohibition:** Solver, Probability Analyzer, Hint Manager, and Solution Player operate strictly on observable `GameState` (`width`, `height`, `mineCount`, `adjacentMineCounts` of revealed cells, `revealedCells`, and optionally `flaggedCells`).
- **`trustPlayerFlags`:** defaults to `false`. When `true`, UI displays a clear accuracy warning and Solver attributes which flag assumptions triggered `CONTRADICTION`.
- **Probability Statuses:**
  - `EXACT`: full exact enumeration across frontier components + exact DP global mine-budget convolution + symmetrical non-frontier binomial combinatorics.
  - `ESTIMATED`: bounded Monte Carlo sampling fallback when exact limits (`maxStates`, `timeoutSeconds`, `maxComponentVars`) are reached, labeled with warnings and `isExact=false`.
  - `UNAVAILABLE`: limits exceeded before producing reliable estimates.
  - Low mine probabilities are **never** promoted to guaranteed deductions.
- **Hint Manager (No Auto Apply):**
  - Supports `SAFE_CELL`, `MINE_CELL`, `LOGIC_EXPLANATION`, `PROBABILITY_HINT`, and `NO_LOGIC_MOVE`.
  - Never mutates the board automatically. Deducts `hintPenalty = 5` once per unique observable board/hint signature (`hintSignature`); duplicate requests on the same board state or passive `NO_LOGIC_MOVE` incur zero repeat penalty. Viewing Solver/Probability incurs zero penalty.

## 5. Scoring, Session Recovery & Timer Policy
- **Classic Mode Score Formula (Server-Authoritative):**
  $$\text{Score} = \max(0,\ \text{Base} + \text{CompletionBonus} + \text{EfficiencyBonus} - \text{HintPenalty})$$
  - `ErrorPenalty = 0` always in Classic Mode. Active (`READY`/`PLAYING`/`PAUSED`) or `LOST` games score `0`.
  - Beginner (`Base=100, Comp=50, MaxEff=50`), Intermediate (`Base=200, Comp=100, MaxEff=100`), Expert (`Base=350, Comp=150, MaxEff=150`), Custom (`Base=150, Comp=75, MaxEff=75`).
- **Timer & Recovery Rules:**
  - `READY` and `PAUSED` timers remain frozen regardless of elapsed wall time.
  - `PLAYING` sessions persist internal recovery snapshots to `activeGames` on each state-mutating request and resume from saved `elapsedSeconds` upon restart without adding server-offline downtime.
  - `WON`/`LOST` sessions are recorded idempotently once in `history.json` and removed from `activeGames`. Explicitly calling **Abandon** increments `abandonedGames` without touching `totalGames`, `wins`, or `losses`.
