# Nonogram Studio — Data Model & Schemas (Phase 1)

## 1. Cell State Enum (`CellState`)
```python
class CellState(str, Enum):
    UNKNOWN = "UNKNOWN"  # Undetermined
    FILLED = "FILLED"    # Painted black (1 / #)
    EMPTY = "EMPTY"      # Confirmed white / X (0 / .)
```

---

## 2. Canonical Puzzle Input JSON (`StandardPuzzleJSON`)
Exported JSON strictly uses `[]` for all-white rows/columns (`[0]` accepted only in input compatibility mode and normalized to `[]`):
```json
{
  "width": 5,
  "height": 5,
  "rows": [[1], [3], [1, 1], [3, 1], [5]],
  "columns": [[1], [3], [5], [3], [1]]
}
```
Validation rules:
- `width >= 1`, `height >= 1`
- `len(rows) == height`, `len(columns) == width`
- Every clue group `v >= 1`, `sum(line) + max(0, len(line) - 1) <= line_len`
- `sum(sum(r) for r in rows) == sum(sum(c) for c in columns)`

---

## 3. Scoring Configuration (`ScoringConfig`)
```json
{
  "enabled": true,
  "base_completion": 100,
  "no_hint_bonus": 20,
  "no_error_bonus": 20,
  "hint_penalty": 5,
  "error_penalty": 2
}
```

---

## 4. Saved Level Record (`LevelRecord`)
Stored as JSON under `NonogramStudio/data/levels/{id}.json`:
```json
{
  "id": "classic-heart-5x5",
  "name": "Heart 5x5",
  "description": "Màn khởi động hình trái tim đơn giản.",
  "width": 5,
  "height": 5,
  "rows": [[1, 1], [5], [5], [3], [1]],
  "columns": [[2], [4], [4], [4], [2]],
  "answer": [
    [0, 1, 0, 1, 0],
    [1, 1, 1, 1, 1],
    [1, 1, 1, 1, 1],
    [0, 1, 1, 1, 0],
    [0, 0, 1, 0, 0]
  ],
  "difficulty": "easy",
  "pack": "Starter",
  "is_favorite": false,
  "published": true,
  "scoring": {
    "enabled": true,
    "base_completion": 100,
    "no_hint_bonus": 20,
    "no_error_bonus": 20,
    "hint_penalty": 5,
    "error_penalty": 2
  },
  "created_at": "2026-12-23T09:00:00+00:00",
  "updated_at": "2026-12-23T09:00:00+00:00"
}
```
*(Notes: `answer` is optional for solver-created levels; `0` = `EMPTY`, `1` = `FILLED` in compact saved answers; all-white rows normalize to `[]`.)*

---

## 5. Solver Request & Result (`SolverRequest`, `SolverResult`, `SolutionStep`)

### Solver Request
```json
{
  "width": 5,
  "height": 5,
  "rows": [[1], [3], [1, 1], [3, 1], [5]],
  "columns": [[1], [3], [5], [3], [1]],
  "max_states": 100000,
  "timeout_seconds": 10.0,
  "max_solutions": 2,
  "max_line_patterns": 50000,
  "record_steps": true
}
```

### Solution Step (`SolutionStep`)
```json
{
  "stepNumber": 1,
  "technique": "FULL_LINE",
  "affectedCells": [[4, 0], [4, 1], [4, 2], [4, 3], [4, 4]],
  "newStates": ["FILLED", "FILLED", "FILLED", "FILLED", "FILLED"],
  "explanation": "Hàng 5 có gợi ý [5] bằng đúng chiều rộng 5, toàn bộ ô bắt buộc tô đen.",
  "sourceLine": {"axis": "row", "index": 4},
  "isGuess": false,
  "boardStateAfterStep": [
    ["UNKNOWN", "UNKNOWN", "UNKNOWN", "UNKNOWN", "UNKNOWN"],
    ["UNKNOWN", "UNKNOWN", "UNKNOWN", "UNKNOWN", "UNKNOWN"],
    ["UNKNOWN", "UNKNOWN", "UNKNOWN", "UNKNOWN", "UNKNOWN"],
    ["UNKNOWN", "UNKNOWN", "UNKNOWN", "UNKNOWN", "UNKNOWN"],
    ["FILLED", "FILLED", "FILLED", "FILLED", "FILLED"]
  ]
}
```
Valid `technique` values: `"FULL_LINE"`, `"OVERLAP"`, `"CROSS_REFERENCE"`, `"BACKTRACKING_GUESS"`.

### Solver Result (`SolverResult`)
```json
{
  "status": "UNIQUE_SOLUTION",
  "solutions_count": 1,
  "solutions": [...],
  "states_explored": 4,
  "elapsed_ms": 1.25,
  "limit_hit": null,
  "steps": [...],
  "certain_cells": {"filled": [...], "empty": [...]},
  "message": "Tìm thấy lời giải duy nhất."
}
```
Possible `status` enum values: `"INVALID_INPUT"`, `"NO_SOLUTION"`, `"UNIQUE_SOLUTION"`, `"MULTIPLE_SOLUTIONS"`, `"SEARCH_LIMIT_REACHED"`.

---

## 6. Live Gameplay Session State (`GameState`)
```json
{
  "level_id": "classic-heart-5x5",
  "validation_mode": "puzzle",
  "check_errors_immediately": true,
  "board": [["UNKNOWN", ...]],
  "hints_used": 0,
  "error_count": 0,
  "has_active_contradiction": false,
  "determined_cells": 0,
  "total_cells": 25,
  "completed": false,
  "score_breakdown": {
    "base": 0,
    "bonus": 0,
    "penalty": 0,
    "total": 0
  }
}
```
