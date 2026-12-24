# Minesweeper Studio — Data Model & Contracts (Phase 1)

*(Contracts defined for upcoming Phases 2–8; Phase 1 implements `/api/health` and the Studio shell only.)*

## 1. Minimum Game State
- `boardWidth`, `boardHeight`, `mineCount`, `minePositions` (internal during `READY`/`PLAYING`/`PAUSED`; exposed only after `WON`/`LOST`)
- `revealedCells`, `flaggedCells`, `questionCells`, `questionMarkEnabled` (`false` default)
- `adjacentMineCounts` (`0..8` for revealed safe cells; `null` for all unrevealed cells and mine cells), `gameStatus` (`READY | PLAYING | WON | LOST | PAUSED`)
- `firstClick`, `firstClickMode`, `effectiveFirstClickMode`, `allowFirstClickRelocation`, `elapsedSeconds`, `remainingMineCounter` (`mineCount - flagCount`)
- `difficulty`, `score`, `hintsUsed`, `autoAppliedActions`, `explodedCell`, `wrongFlags`

## 2. Solver Result & Step Contract
- Statuses: `INVALID_INPUT`, `CONTRADICTION`, `SAFE_CELLS_FOUND`, `MINES_FOUND`, `LOGIC_STUCK`, `PROBABILITY_AVAILABLE`, `SEARCH_LIMIT_REACHED`, `SOLVED`.
- `SolutionStep`: `stepNumber`, `technique`, `affectedCells`, `safeCells`, `mineCells`, `explanation`, `constraintReferences`, `isDeduction`, `isProbability`, `isGuess`, `isContradiction`, `boardStateAfterStep`.
- `ProbabilityCellResult`: `mineProbability`, `safeProbability`, `confidence`, `calculationMethod`, `isExact`, `reason`.

## 3. Level Definition vs Progress Persistence (`data/`)
- **Level Definition (`data/levels/{id}.json`)**: `id`, `name`, `description`, `width`, `height`, `mineCount`, `difficulty`, `seed`, `minePositions`, `firstClickMode`, `solvabilityMode`, `requiredTechniques`, `scoreReward`, `published`, `createdAt`, `updatedAt`.
- **Game Progress (`data/progress/{levelId}.json`)**: `levelId`, `revealedCells`, `flaggedCells`, `questionCells`, `questionMarkEnabled`, `elapsedSeconds`, `gameStatus`, `hintsUsed`, `autoAppliedActions`, `score`, `completed`, `puzzleSignature`, `updatedAt` (never mutates level definition).
- **History & Statistics**: `data/history.json` and `data/statistics.json`.
