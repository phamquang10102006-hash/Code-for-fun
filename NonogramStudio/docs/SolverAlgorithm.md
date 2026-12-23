# Nonogram Studio — Solver Algorithm Architecture

## 1. Hybrid Approach: Valid Patterns + O(L·K) Dynamic Programming Line Solver
Enumerating every valid line combination grows exponentially on sparse large grids (`20x20`, `25x25`), so `PuzzleSolver` separates line pattern generation from scalable constraint propagation:

- **Small/Medium pattern inspection (`generate_valid_patterns`)**:
  Generates valid binary completions respecting at least 1 `EMPTY` cell between consecutive groups, strictly bounded by `max_line_patterns`.
- **Large Grid DP Line Solver (`dp_solve_line`)**:
  Runs in $O(L \cdot K)$ time and $O(L \cdot K)$ memory per line ($L$ = line length, $K$ = group count) without storing pattern lists:
  1. Builds prefix-sum barriers for existing `FILLED` and `EMPTY` cells.
  2. Forward DP (`dp_pref[j][pos]`) computes whether/how many ways the first $j$ groups fit cleanly inside `[0..pos)`.
  3. Backward DP (`dp_suff[j][pos]`) checks whether groups $j \dots K-1$ fit cleanly inside `[pos..L)`.
  4. Difference-array sweep over valid placements determines `can_filled[c]`, and prefix/suffix split scan computes `can_empty[c]` for every cell $c \in [0, L)$.
  5. Deduces every logically forced cell (`FILLED`, `EMPTY`, or remaining `UNKNOWN`) and detects contradictions immediately.

## 2. Propagation, Most-Constrained-First Backtracking & Memoization
- `propagate()` alternates row and column DP sweeps to fixpoint while optionally recording deterministic `SolutionStep` records (`FULL_LINE`, `OVERLAP`, `CROSS_REFERENCE`).
- If `UNKNOWN` cells remain after fixpoint propagation, DFS branches on the cell picked by **Most Constrained First (`pick_mcf_unknown_cell`)** — preferring lines with the fewest valid completions and breaking ties toward cells adjacent to already-determined neighbors.
- Canonical `board_key` caching (`visited_dead_states`) prevents re-exploring proven dead branches, while never caching branches aborted by resource limits.

## 3. Resource Limits & Result Classification
Enforced limits: `max_states`, `timeout_seconds`, `max_solutions` (default `2` for fast uniqueness verification), and `max_line_patterns`.

| Status | Meaning |
| :--- | :--- |
| `INVALID_INPUT` | Clue syntax, bounds, negative/decimal tokens, or cross-sum violation |
| `NO_SOLUTION` | Search space exhausted with zero valid solutions |
| `UNIQUE_SOLUTION` | Search exhausted and exactly 1 valid solution exists |
| `MULTIPLE_SOLUTIONS` | At least 2 distinct valid solutions found |
| `SEARCH_LIMIT_REACHED` | `max_states` or `timeout_seconds` hit before proving uniqueness/unsolvability |
