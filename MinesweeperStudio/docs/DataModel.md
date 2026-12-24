# Minesweeper Studio — Data Model & API Contracts

All JSON files under `data/` (overridden by `MINESWEEPER_DATA_DIR`) use `schemaVersion = 1` and atomic replacement writes (`atomic_write_json`).

## 1. Public Gameplay State vs Internal Recovery Snapshot
- **Public `GameState` (`GET /api/play/{id}`, `/reveal`, `/mark`, `/chord`, `/hint`, `/resume-saved`):**
  - `boardWidth`, `boardHeight`, `mineCount`, `revealedCells`, `flaggedCells`, `questionCells`, `questionMarkEnabled`
  - `adjacentMineCounts`: `0..8` for revealed safe cells; **`null` for every unrevealed cell** while `READY | PLAYING | PAUSED`
  - `gameStatus` (`READY | PLAYING | WON | LOST | PAUSED`), `firstClickPending`, `firstClickMode`, `effectiveFirstClickMode`, `allowFirstClickRelocation`, `startCell`
  - `elapsedSeconds`, `remainingMineCounter`, `flagCount`, `revealActions`, `hintsUsed`, `hintPenalty`, `hintHistory`, `score`, `scoreBreakdown` (when computed), `autoAppliedActions`
  - `minePositions`, `explodedCell`, `wrongFlags`: withheld (`null`/omitted) during active play and populated only after `WON` or `LOST`.
- **Internal Recovery Snapshot (`player_progress.json -> activeGames[sessionId]`):**
  - Backend-only record storing `schemaVersion`, `sessionId`, `levelId`, `levelName`, `playMode`, `chordingEnabled`, `puzzleSignature`, `updatedAt`, and `recoverySnapshot` (including placed internal `minePositions`, `chargedHintSignatures`, hints, flags, questions, revealed cells, and `elapsedSeconds`).
  - `ProgressManager.get_progress(include_internal=False)` (served by `GET /api/progress`) strictly strips `minePositions`, `chargedHintSignatures`, and `seed`, exposing only safe summary entries in `activeGames` and `activeSessions`.

## 2. Solver, Probability & Hint Contracts
- **Solver Statuses:** `INVALID_INPUT`, `CONTRADICTION`, `SAFE_CELLS_FOUND`, `MINES_FOUND`, `LOGIC_STUCK`, `PROBABILITY_AVAILABLE`, `SEARCH_LIMIT_REACHED`, `SOLVED`.
- **`SolutionStep`:** `stepNumber`, `technique`, `affectedCells`, `safeCells`, `mineCells`, `explanation`, `constraintReferences`, `isDeduction`, `isProbability`, `isGuess`, `isContradiction`, `boardStateAfterStep`.
- **Extended `/api/solver/analyze` Output:** combines Solver summary (`status`, `certainSafeCells`, `certainMineCells`, `techniquesUsed`, `steps`, `warnings`, `trustPlayerFlags`, `contradictionSources`) with Probability fields (`probabilityStatus`: `EXACT | ESTIMATED | UNAVAILABLE`, `cellProbabilities`, `exactProbabilities`, `estimatedProbabilities`, `totalSolutions`, `nonFrontierProbability`, `componentStatistics`, `statesExplored`, `elapsedMs`).
- **Hint Response:** `hintType` (`SAFE_CELL | MINE_CELL | LOGIC_EXPLANATION | PROBABILITY_HINT | NO_LOGIC_MOVE`), `suggestedCell`, `technique`, `explanation`, `isDeduction`, `isProbability`, `chargesPenalty`, `penaltyApplied`, `penaltyAmount`, `duplicateHint`, `hintSignature`.

## 3. Level Definition, Export/Import & Persistence Schemas
- **Creator Maps (`data/levels/{id}.json`) & Custom Levels (`data/custom_levels/{id}.json`):**
  - `schemaVersion`, `id`, `name`, `description`, `category` (`custom | creator | preset | builtin`), `width`, `height`, `mineCount`, `difficulty`, `playMode` (`random | fixed`), `seed`, `minePositions`, `startCell`, `firstClickMode`, `solvabilityMode`, `published`, `puzzleSignature`, `createdAt`, `updatedAt`.
- **Level Export (`minesweeper-studio-level`) & Bundle (`minesweeper-studio-bundle`):**
  - Validates `schemaVersion == 1`, integer bounds (`1 ≤ width ≤ 60`, `1 ≤ height ≤ 50`), coordinate pairs `[row, col]`, strict key whitelist (`_ALLOWED_IMPORT_KEYS`), ID safety (`^[a-zA-Z0-9_-]{1,64}$`), duplicate policy (`reject | rename | overwrite`), and `overwritePublished` protection.
- **Progress, History & Statistics (`data/progress/`):**
  - `player_progress.json`: `schemaVersion`, `totalGames`, `wins`, `losses`, `abandonedGames`, `highestScore`, `bestCompletionTimeSeconds`, `totalHintsUsed`, `completedLevels`, `activeGames`, `updatedAt`.
  - `history.json`: list of completed game summaries keyed uniquely by `sessionId` (`schemaVersion`, `levelId`, `levelName`, `difficulty`, `playMode`, `gameStatus`, `elapsedSeconds`, `hintsUsed`, `revealActions`, `baseScore`, `completionBonus`, `efficiencyBonus`, `hintPenalty`, `errorPenalty`, `finalScore`, `completedAt`).
  - `statistics.json`: recomputed directly from `history.json` (`totalGames`, `wins`, `losses`, `winRate`, `averageCompletionTime`, `bestCompletionTime`, `averageScore`, `highestScore`, `averageHintsUsed`, `byDifficulty`, `byLevel`).
- **Backup Bundle (`minesweeper-studio-backup`):**
  - `schemaVersion: 1`, `format: "minesweeper-studio-backup"`, `backedUpAt`, `playerProgress`, `history`, `statistics`.
- **Integrity Report (`/api/integrity/check`, `/api/integrity/repair`):**
  - `consistent`, `issuesFound`, `duplicatesRemoved`, `repairedProgressFromHistory`, `rebuiltStatistics`, `historyCount`, `totalGames`, `activeSessionsCount`, `activeGamesCount`, `corruptedRecovered`.
