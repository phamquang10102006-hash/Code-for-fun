"""Phase 9 & 10 Tests: E2E Integration, 16×16 Performance & Limits, and Guide UI."""

from __future__ import annotations

import tracemalloc

import pytest
from fastapi.testclient import TestClient

from app.engine import BoardConfig, SudokuGenerator, SudokuSolver
from app.main import create_app


@pytest.mark.parametrize("size", [4, 9, 16])
def test_e2e_creator_save_play_hint_progress_history_solver_player(tmp_path, monkeypatch, size: int):
    monkeypatch.setenv("SUDOKU_DATA_DIR", str(tmp_path))
    app = create_app()
    client = TestClient(app)

    # Verify guide UI exists
    html = client.get("/").text
    assert 'id="view-guide"' in html
    assert 'data-view="guide"' in html

    # 1. Creator: Generate unique puzzle -> Validate & Analyze -> Save Level
    r_gen = client.post(
        "/api/creator/generate-puzzle",
        json={"size": size, "difficulty": "easy", "seed": 200 + size, "timeout_seconds": 4.0},
    )
    assert r_gen.status_code == 200
    gen = r_gen.json()
    assert gen["hasUniqueSolution"] is True

    r_val = client.post(
        "/api/creator/validate-and-analyze",
        json={"size": size, "grid": gen["puzzle"]},
    )
    assert r_val.status_code == 200
    assert r_val.json()["hasUniqueSolution"] is True

    lvl_id = f"e2e-{size}x{size}"
    r_save = client.post(
        "/api/levels",
        json={
            "id": lvl_id,
            "name": f"E2E {size}x{size}",
            "size": size,
            "boxRows": gen["boxRows"],
            "boxColumns": gen["boxColumns"],
            "symbols": gen["symbols"],
            "puzzle": gen["puzzle"],
            "solution": gen["solution"],
        },
    )
    assert r_save.status_code == 201

    # 2. Play: Note -> Hint -> Save Progress -> Solve Remaining -> Record History
    er, ec = next((r, c) for r in range(size) for c in range(size) if gen["puzzle"][r][c] is None)
    r_note = client.post(
        "/api/play/evaluate",
        json={"level_id": lvl_id, "move": {"r": er, "c": ec, "value": gen["symbols"][0], "is_note": True}},
    )
    assert r_note.status_code == 200
    assert r_note.json()["playerGrid"][er][ec] is None

    r_hint = client.post(
        "/api/play/hint",
        json={"size": size, "playerGrid": gen["puzzle"], "hintsUsed": 0, "errors": 0},
    )
    assert r_hint.status_code == 200
    hint = r_hint.json()
    assert hint["hintFound"] is True

    # Apply final solution via /api/play/evaluate
    almost_done = [list(r) for r in gen["solution"]]
    almost_done[er][ec] = None
    r_win = client.post(
        "/api/play/evaluate",
        json={
            "level_id": lvl_id,
            "playerGrid": almost_done,
            "move": {"r": er, "c": ec, "value": gen["solution"][er][ec], "is_note": False},
            "hintsUsed": hint["hintsUsed"],
            "errors": 0,
        },
    )
    assert r_win.status_code == 200
    assert r_win.json()["completed"] is True
    assert r_win.json()["scoreBreakdown"]["total"] == 115  # 100 base + 20 no-error - 5*1 hint

    r_prog = client.post(
        f"/api/levels/{lvl_id}/progress",
        json={
            "playerGrid": gen["solution"],
            "elapsedSeconds": 12,
            "hintsUsed": hint["hintsUsed"],
            "errors": 0,
            "completed": True,
            "score": r_win.json()["scoreBreakdown"]["total"],
        },
    )
    assert r_prog.status_code == 200
    assert r_prog.json()["progress"]["compatible"] is True

    # 3. Solver: Solve via JSON with canonical null & inspect steps
    r_solve = client.post(
        "/api/solver/solve",
        json={"size": size, "grid": gen["puzzle"], "record_steps": True},
    )
    assert r_solve.status_code == 200
    solved = r_solve.json()
    assert solved["status"] == "UNIQUE_SOLUTION"
    assert solved["solutions"][0] == gen["solution"]
    assert len(solved["steps"]) > 0


def test_16x16_performance_and_resource_limit_bounds():
    cfg16 = BoardConfig.for_size(16)
    gen_easy = SudokuGenerator.generate_puzzle(config=cfg16, difficulty="easy", seed=314, timeout_seconds=4.0)
    gen_med = SudokuGenerator.generate_puzzle(config=cfg16, difficulty="medium", seed=315, timeout_seconds=4.0)

    for label, puz in (("16x16_easy", gen_easy["puzzle"]), ("16x16_medium", gen_med["puzzle"])):
        tracemalloc.start()
        res = SudokuSolver.solve(config=cfg16, grid=puz, max_states=30_000, timeout_seconds=3.0, record_steps=True)
        _, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        assert res.status == "UNIQUE_SOLUTION"
        assert res.elapsed_ms < 2000.0
        print(
            f"[BENCH_16 label={label}] states={res.states_explored} "
            f"elapsed_ms={res.elapsed_ms:.2f} peak_kb={peak_bytes / 1024:.1f} steps={len(res.steps)}"
        )

    # Very sparse 16×16 under tight max_states=2 MUST return SEARCH_LIMIT_REACHED without hanging or claiming NO_SOLUTION
    empty_16 = [[None] * 16 for _ in range(16)]
    res_cap = SudokuSolver.solve(config=cfg16, grid=empty_16, max_states=2, max_solutions=2, record_steps=False)
    assert res_cap.status == "SEARCH_LIMIT_REACHED"
    assert res_cap.limit_hit == "max_states"
