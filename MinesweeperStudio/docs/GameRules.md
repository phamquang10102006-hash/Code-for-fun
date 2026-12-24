# Minesweeper Studio — Game Rules & Specification (Phase 1)

## 1. Standard Difficulties (Width = Columns, Height = Rows)
| Difficulty | Width | Height | Mine Count |
| :--- | :---: | :---: | :---: |
| Beginner | 9 | 9 | 10 |
| Intermediate | 16 | 16 | 40 |
| Expert | 30 | 16 | 99 |
| Custom | Configurable | Configurable | Configurable |

## 2. Board Rules & Question Mark Mode
- Cell states while unrevealed:
  - **Default (`questionMarkEnabled = false`)**: `Unmarked ↔ Flagged`.
  - **Question Mark Mode (`questionMarkEnabled = true`)**: `Unmarked → Flagged → Question → Unmarked`.
- `Question` (`?`) does **not** count as `Flag` and does **not** change `remainingMineCounter = mineCount - len(flaggedCells)`.
- Revealed cells show `1–8` adjacent mines, or blank (`0`) with Flood Fill expanding safe regions.
- Cannot open an already revealed cell or a `Flagged` cell; cannot flag/question an already revealed cell.
- **First Click Safety**:
  - **Random / Seeded Free Play**: defaults to `SAFE_ZERO_REGION` (3×3 neighborhood around first click kept mine-free; falls back to `SAFE_CELL` only when mathematically unavoidable due to mine density). Mines are finalized after the first click.
  - **Fixed Published Level (`allow_first_click_relocation=False`)**: never mutates published `minePositions` and never silently downgrades `SAFE_ZERO_REGION` to `SAFE_CELL`; levels use an authored safe `startCell` or explicit fixed-board start.
  - **Remix / Sandbox (`allow_first_click_relocation=True`)**: relocates mines consistently for the configured `firstClickMode` only when explicitly enabled.
- **Win/Lose (Classic Mode)**:
  - Clicking a mine ends the game immediately as `LOST` (no `ErrorPenalty`).
  - Opening all non-mine cells wins (`WON`); flag count does not have to equal `mineCount`.

## 3. Solver & `trustPlayerFlags` Policy
- **Default (`trustPlayerFlags = false`)**: Solver ignores `flaggedCells`, building constraints strictly from `revealedCells`, number values, and `mineCount`.
- **Opt-in (`trustPlayerFlags = true`)**: UI/API warns visibly that results depend on flag accuracy; if trusted flags cause `CONTRADICTION`, Solver identifies which flag assumptions caused it.
- Solver analyzes and displays results only (`autoApply` disabled by default). If optional Auto Apply is used, automated actions are recorded separately (`autoAppliedActions`).
- Probability Analyzer distinguishes exact component calculations (`isExact = true`) from bounded estimates (`isExact = false`); UI must never present a probability suggestion as a guaranteed deduction.

## 4. Classic Mode Scoring (`ScoreManager`)
$$\text{Score} = \max(0,\ \text{Base} + \text{CompletionBonus} + \text{EfficiencyBonus} - \text{HintPenalty})$$
- **No `ErrorPenalty` in Classic Mode**: placing flags incorrectly, tentative deductions, or cell reveal counts are never scored as errors. Opening a cell proven safe by Solver/Hint never incurs an error; requesting a Hint applies `HintPenalty`.
- Practice / special modes (if added later) may define separate `ErrorPenalty` rules without altering Classic Mode.
