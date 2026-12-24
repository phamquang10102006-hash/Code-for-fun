# Sudoku Studio — Data Model & JSON Schemas (Phase 1)

## 1. Board Configuration (`BoardConfig`)
```json
{
  "size": 9,
  "boxRows": 3,
  "boxColumns": 3,
  "symbols": ["1", "2", "3", "4", "5", "6", "7", "8", "9"]
}
```
Supported presets:
- **4×4**: `size=4, boxRows=2, boxColumns=2, symbols=["1","2","3","4"]`
- **9×9**: `size=9, boxRows=3, boxColumns=3, symbols=["1","2","3","4","5","6","7","8","9"]`
- **16×16**: `size=16, boxRows=4, boxColumns=4, symbols=["1","2","3","4","5","6","7","8","9","A","B","C","D","E","F","G"]`

Invariant: `size == boxRows * boxColumns`, `len(symbols) == size`, all symbols distinct non-empty strings.

---

## 2. Canonical Puzzle Input JSON (`StandardSudokuJSON`)
**Mandatory Rule**: Empty cells are strictly `null` (`None` in Python). Every non-empty cell is a string from `symbols`.
```json
{
  "size": 9,
  "boxRows": 3,
  "boxColumns": 3,
  "symbols": ["1", "2", "3", "4", "5", "6", "7", "8", "9"],
  "grid": [
    ["5", "3", null, null, "7", null, null, null, null],
    ["6", null, null, "1", "9", "5", null, null, null],
    [null, "9", "8", null, null, null, null, "6", null],
    ["8", null, null, null, "6", null, null, null, "3"],
    ["4", null, null, "8", null, "3", null, null, "1"],
    ["7", null, null, null, "2", null, null, null, "6"],
    [null, "6", null, null, null, null, "2", "8", null],
    [null, null, null, "4", "1", "9", null, null, "5"],
    [null, null, null, null, "8", null, null, "7", "9"]
  ]
}
```
*(Compatibility mode in `SudokuValidator` converts integer/string `0`, `"."`, `""`, and `null` on input to canonical `null`, and normalizes lowercase `a–g` to `A–G` for `16×16`. Exported JSON always emits `null` and canonical uppercase symbols.)*

---

## 3. Scoring Configuration (`ScoreConfig`)
```json
{
  "enabled": true,
  "base": 100,
  "noHintBonus": 20,
  "noErrorBonus": 20,
  "hintPenalty": 5,
  "errorPenalty": 2
}
```

---

## 4. Saved Level Record (`LevelRecord`)
Stored separately from player progress under `SudokuStudio/data/levels/{id}.json`:
```json
{
  "id": "classic-9x9-starter",
  "name": "Classic 9×9 #1",
  "description": "Đề Sudoku 9×9 chuẩn có nghiệm duy nhất.",
  "size": 9,
  "boxRows": 3,
  "boxColumns": 3,
  "symbols": ["1", "2", "3", "4", "5", "6", "7", "8", "9"],
  "puzzle": [
    ["5", "3", null, null, "7", null, null, null, null]
  ],
  "solution": [
    ["5", "3", "4", "6", "7", "8", "9", "1", "2"]
  ],
  "difficulty": "easy",
  "emptyCellCount": 51,
  "requiredTechniques": ["NAKED_SINGLE", "HIDDEN_SINGLE"],
  "scoreReward": {
    "enabled": true,
    "base": 100,
    "noHintBonus": 20,
    "noErrorBonus": 20,
    "hintPenalty": 5,
    "errorPenalty": 2
  },
  "hasUniqueSolution": true,
  "isFavorite": false,
  "published": true,
  "createdAt": "2026-12-23T10:00:00+00:00",
  "updatedAt": "2026-12-23T10:00:00+00:00"
}
```
*(In full files, `puzzle` and `solution` are `size × size` grids. `solution` may be `null` only if an unverified/multi-solution draft is stored unpublished or explicitly marked `hasUniqueSolution=false`.)*

---

## 5. Isolated Player Progress Record (`PlayerProgressRecord`)
Stored under `SudokuStudio/data/progress/{level_id}.json` — **never modifies the original level file**:
```json
{
  "levelId": "classic-9x9-starter",
  "size": 9,
  "puzzleSignature": "sha256-of-canonical-puzzle-grid",
  "levelUpdatedAt": "2026-12-23T10:00:00+00:00",
  "playerGrid": [
    ["5", "3", null, null, "7", null, null, null, null]
  ],
  "notes": [
    [[], [], ["1", "2", "4"], ["2", "6"], [], ["2", "4", "6", "8"], ["4", "8", "9"], ["1", "2", "4", "9"], ["2", "4", "8"]]
  ],
  "elapsedSeconds": 42,
  "hintsUsed": 0,
  "errors": 0,
  "completed": false,
  "score": 0,
  "compatible": true,
  "updatedAt": "2026-12-23T10:05:00+00:00"
}
```
- **Incompatibility Handling**: When loading progress, `LevelManager` verifies `size == level.size` and `puzzleSignature == hash(level.puzzle)`. If the creator later modifies the puzzle or resizes the level, the stale progress is flagged `compatible=false` (and safely archived/reset on user confirmation) instead of corrupting the board or overwriting given cells.

---

## 6. Solver & SolutionPlayer Contracts (`SolverResult`, `SolutionStep`)

### `SolutionStep`
```json
{
  "stepNumber": 1,
  "technique": "NAKED_SINGLE",
  "affectedCells": [{"r": 0, "c": 2}],
  "explanation": "Ô (Hàng 1, Cột 3) chỉ còn một ứng viên hợp lệ là '4'.",
  "candidateChanges": [
    {"r": 0, "c": 2, "before": ["1", "2", "4"], "after": ["4"]}
  ],
  "valueChanges": [
    {"r": 0, "c": 2, "before": null, "after": "4"}
  ],
  "isGuess": false,
  "isContradiction": false,
  "boardStateAfterStep": [
    ["5", "3", "4", null, "7", null, null, null, null]
  ]
}
```
- Allowed `technique` values:
  `NAKED_SINGLE`, `HIDDEN_SINGLE`, `NAKED_PAIR`, `HIDDEN_PAIR`, `POINTING_PAIR`, `BOX_LINE_REDUCTION`, `X_WING`, `BACKTRACKING_GUESS`, `BACKTRACKING_CONTRADICTION`.

### `SolverResult`
- `status`: `"INVALID_INPUT" | "NO_SOLUTION" | "UNIQUE_SOLUTION" | "MULTIPLE_SOLUTIONS" | "SEARCH_LIMIT_REACHED"`
- `solutions`: `list[list[list[str]]]` (empty on `NO_SOLUTION` / `INVALID_INPUT`; up to `max_solutions`)
- `solutionsCount`: `int`
- `statesExplored`: `int`
- `elapsedMs`: `float`
- `limitHit`: `"max_states" | "timeout_seconds" | null`
- `steps`: `list[SolutionStep]`
- `requiredTechniques`: `list[str]`
- `message`: `str`
