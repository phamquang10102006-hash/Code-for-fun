"""Phase 3 tests: Creator API, LevelManager, ScoreManager, and DP Line Solver uniqueness checks."""

from __future__ import annotations

import json
from fastapi.testclient import TestClient

from app.engine import (
    CellState,
    LevelManager,
    PuzzleAnalyzer,
    PuzzleSolver,
    ScoreManager,
    ScoringConfig,
)
from app.main import app


def test_score_manager_formula_and_no_score_mode():
    cfg = ScoringConfig(enabled=True, base_completion=100, no_hint_bonus=20, no_error_bonus=20, hint_penalty=5, error_penalty=2)
    mgr = ScoreManager(cfg)
    perfect = mgr.calculate_score(completed=True, hints_used=0, error_count=0)
    assert perfect["total"] == 140

    with_penalties = mgr.calculate_score(completed=True, hints_used=2, error_count=3)
    # 100 base + 0 bonus - (10 + 6) = 84
    assert with_penalties["total"] == 84

    # Clamp at 0 (never negative)
    zero_floor = mgr.calculate_score(completed=False, hints_used=5, error_count=5)
    assert zero_floor["total"] == 0

    disabled = ScoreManager(ScoringConfig(enabled=False)).calculate_score(completed=True, hints_used=0, error_count=0)
    assert disabled["enabled"] is False
    assert disabled["total"] == 0


def test_dp_solver_and_uniqueness_classification():
    # Unique 5x5 Heart
    unique_res = PuzzleAnalyzer.check_uniqueness(
        width=5,
        height=5,
        rows=[[1, 1], [5], [5], [3], [1]],
        columns=[[2], [4], [4], [4], [2]],
    )
    assert unique_res.status == "UNIQUE_SOLUTION"
    assert unique_res.solutions_count == 1

    # Multiple solutions: 2x2 diagonal checkerboard (1,1 / 1,1)
    multi_res = PuzzleAnalyzer.check_uniqueness(
        width=2,
        height=2,
        rows=[[1], [1]],
        columns=[[1], [1]],
    )
    assert multi_res.status == "MULTIPLE_SOLUTIONS"
    assert multi_res.solutions_count == 2

    # Unsolvable: 3x3 impossible clues matching sum=4 (row 1=[] blocks column 3 from placing [2])
    no_sol = PuzzleAnalyzer.check_uniqueness(
        width=3,
        height=3,
        rows=[[3], [], [1]],
        columns=[[1], [1], [2]],
    )
    assert no_sol.status == "NO_SOLUTION"
    assert no_sol.solutions_count == 0

    # Resource limit hit must NOT return NO_SOLUTION
    limit_res = PuzzleSolver.solve(
        width=6,
        height=6,
        rows=[[1], [1], [1], [1], [1], [1]],
        columns=[[1], [1], [1], [1], [1], [1]],
        max_states=1,
        max_solutions=2,
    )
    assert limit_res.status == "SEARCH_LIMIT_REACHED"


def test_level_manager_filters_copy_and_batch_import_export(tmp_path):
    mgr = LevelManager(storage_dir=tmp_path, seed_defaults=True)
    assert len(mgr.list_levels()) == 3
    assert len(mgr.list_levels(difficulty="medium")) == 1
    assert len(mgr.list_levels(favorite_only=True)) == 1

    copied = mgr.copy_level("heart-5x5", new_id="heart-copy", new_name="Heart Copy")
    assert copied["id"] == "heart-copy"

    batch_json = mgr.export_batch_json()
    parsed_batch = json.loads(batch_json)
    assert len(parsed_batch["levels"]) == 4

    mgr2 = LevelManager(storage_dir=tmp_path / "dest", seed_defaults=False)
    imported = mgr2.import_json(batch_json, overwrite=False)
    assert len(imported) == 4


def test_api_creator_workflow_and_level_persistence(tmp_path, monkeypatch):
    monkeypatch.setenv("NONOGRAM_LEVELS_DIR", str(tmp_path))
    client = TestClient(app)

    r_home = client.get("/")
    assert r_home.status_code == 200
    assert "Nonogram Studio" in r_home.text
    assert 'data-preset="25"' in r_home.text

    # Generate clues from grid
    grid = [
        ["FILLED", "EMPTY", "FILLED"],
        ["EMPTY", "EMPTY", "EMPTY"],
        ["FILLED", "FILLED", "FILLED"],
    ]
    r_clues = client.post("/api/creator/clues", json={"grid": grid})
    assert r_clues.status_code == 200
    clues_data = r_clues.json()
    assert clues_data["rows"] == [[1, 1], [], [3]]
    assert clues_data["columns"] == [[1, 1], [1], [1, 1]]

    # Check uniqueness via API
    r_check = client.post(
        "/api/creator/check",
        json={
            "width": 3,
            "height": 3,
            "rows": clues_data["rows"],
            "columns": clues_data["columns"],
        },
    )
    assert r_check.status_code == 200
    assert r_check.json()["status"] == "UNIQUE_SOLUTION"

    # Save custom level & export
    r_save = client.post(
        "/api/levels",
        json={
            "id": "crown-3x3",
            "name": "Crown 3x3",
            "width": 3,
            "height": 3,
            "rows": clues_data["rows"],
            "columns": clues_data["columns"],
            "answer": [[1, 0, 1], [0, 0, 0], [1, 1, 1]],
            "difficulty": "easy",
            "scoring": {"enabled": True, "base_completion": 120},
        },
    )
    assert r_save.status_code == 201
    assert r_save.json()["level"]["rows"] == [[1, 1], [], [3]]
    assert client.get("/api/levels/crown-3x3").status_code == 200

    # Packs list, favorite toggle, and batch export
    r_packs = client.get("/api/levels/packs")
    assert r_packs.status_code == 200
    assert "Starter" in r_packs.json()["packs"]

    r_fav = client.post("/api/levels/crown-3x3/favorite")
    assert r_fav.status_code == 200
    assert r_fav.json()["level"]["is_favorite"] is True

    r_fav_list = client.get("/api/levels?favorite_only=true")
    assert any(l["id"] == "crown-3x3" for l in r_fav_list.json()["levels"])

    r_exp_all = client.get("/api/levels/export-all")
    assert r_exp_all.status_code == 200
    assert len(json.loads(r_exp_all.text)["levels"]) >= 4
