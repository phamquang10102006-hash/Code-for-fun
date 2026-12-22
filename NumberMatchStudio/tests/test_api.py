"""End-to-end FastAPI integration tests for Number Match Studio."""

from __future__ import annotations

import json
from fastapi.testclient import TestClient

from app.main import app


def test_api_home_and_health():
    client = TestClient(app)
    r_home = client.get("/")
    assert r_home.status_code == 200
    assert "Number Match Studio" in r_home.text

    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "ok"


def test_api_level_creator_full_lifecycle(tmp_path, monkeypatch):
    monkeypatch.setenv("NUMBER_MATCH_LEVELS_DIR", str(tmp_path))
    client = TestClient(app)

    # Default sample levels seeded
    r_list = client.get("/api/levels")
    assert r_list.status_code == 200
    assert len(r_list.json()["levels"]) == 4

    # Create
    r_create = client.post(
        "/api/levels",
        json={
            "id": "api-level-1",
            "name": "API Level",
            "grid": [[2, None, None, 3], [1, None, None, 4]],
            "max_adds": 2,
            "max_hints": 1,
            "scoring": {"pair_base_score": 20, "score_multiplier": 2.0, "formula_mode": "flat"},
        },
    )
    assert r_create.status_code == 201
    assert r_create.json()["level"]["rows"] == 2

    # Export & Copy
    r_exp = client.get("/api/levels/api-level-1/export")
    assert r_exp.status_code == 200
    exported_data = json.loads(r_exp.text)
    assert exported_data["id"] == "api-level-1"

    r_copy = client.post("/api/levels/api-level-1/copy", json={"new_id": "api-level-copy"})
    assert r_copy.status_code == 201

    # Import new
    exported_data["id"] = "api-level-imported"
    r_imp = client.post(
        "/api/levels/import",
        json={"raw_json": json.dumps(exported_data), "overwrite": False},
    )
    assert r_imp.status_code == 201

    # Delete
    r_del = client.delete("/api/levels/api-level-copy")
    assert r_del.status_code == 200
    assert client.get("/api/levels/api-level-copy").status_code == 404


def test_api_playtest_gameplay_and_solver():
    client = TestClient(app)

    # Analyze text input 2..3 / 1..4
    r_an = client.post(
        "/api/engine/analyze",
        json={"board_text": "2..3\n1..4", "max_adds": 3},
    )
    assert r_an.status_code == 200
    an = r_an.json()
    assert an["remaining_numbers"] == 4
    assert an["valid_pair_count"] == 0

    # Append numbers via API -> must yield 1423 appended row
    r_app = client.post(
        "/api/engine/append",
        json={"grid": an["grid"], "adds_used": 0, "max_adds": 3, "current_score": 0},
    )
    assert r_app.status_code == 200
    app_data = r_app.json()
    assert app_data["appended_sequence"] == [1, 4, 2, 3]
    assert app_data["adds_used"] == 1

    # Hint highlights without mutating board
    r_hint = client.post(
        "/api/engine/hint",
        json={"grid": app_data["grid"], "hints_used": 0, "max_hints": 2, "adds_used": 1, "max_adds": 3},
    )
    assert r_hint.status_code == 200
    hint = r_hint.json()
    assert hint["action"] == "highlight_pair"
    assert hint["pair"] is not None

    # Execute match on (0,3)=3 and (1,3)=3 -> valid vertical match after upward 1423 append
    r_match = client.post(
        "/api/engine/match",
        json={
            "grid": app_data["grid"],
            "pos1": [0, 3],
            "pos2": [1, 3],
            "adds_used": 1,
            "max_adds": 3,
            "current_score": 0,
        },
    )
    assert r_match.status_code == 200
    assert r_match.json()["score"] > 0

    # Solve 2..3 / 1..4 completely via /api/solver/solve
    r_solve = client.post(
        "/api/solver/solve",
        json={"board_text": "2..3\n1..4", "max_adds": 3, "optimization_target": "fewest_adds"},
    )
    assert r_solve.status_code == 200
    solved = r_solve.json()
    assert solved["status"] == "solved"
    assert solved["adds_used"] == 1
    assert solved["steps"][-1]["remaining_after"] == 0


def test_api_supports_arbitrary_column_counts(tmp_path, monkeypatch):
    monkeypatch.setenv("NUMBER_MATCH_LEVELS_DIR", str(tmp_path))
    client = TestClient(app)

    # UI exposes explicit rows/cols controls
    html = client.get("/").text
    assert 'id="creator-cols-input"' in html
    assert 'id="solver-cols-input"' in html
    assert 'id="creator-resize-btn"' in html
    assert 'id="solver-resize-btn"' in html

    # 9-column level creation and solving
    r_create_9 = client.post(
        "/api/levels",
        json={
            "id": "level-9-cols",
            "name": "9 Columns Standard",
            "grid": [
                [1, 2, 3, 4, 5, 6, 7, 8, 9],
                [9, 8, 7, 6, 5, 4, 3, 2, 1],
            ],
            "max_adds": 2,
        },
    )
    assert r_create_9.status_code == 201
    assert r_create_9.json()["level"]["cols"] == 9

    # 6-column text analyze & solve
    r_solve_6 = client.post(
        "/api/solver/solve",
        json={"board_text": "15..59\n28..37", "max_adds": 0, "optimization_target": "fewest_moves"},
    )
    assert r_solve_6.status_code == 200
    assert r_solve_6.json()["status"] == "solved"


def test_api_selectable_append_rules(tmp_path, monkeypatch):
    monkeypatch.setenv("NUMBER_MATCH_LEVELS_DIR", str(tmp_path))
    client = TestClient(app)

    html = client.get("/").text
    assert 'id="cfg-append-order"' in html
    assert 'id="cfg-append-placement"' in html
    assert 'id="solver-append-order"' in html
    assert 'id="solver-append-placement"' in html
    assert 'id="solver-loading-box"' in html
    assert 'class="spinner"' in html

    # Append via engine endpoint with top_to_bottom + new_row
    r_app = client.post(
        "/api/engine/append",
        json={
            "grid": [[2, None, 3, None], [1, 4, None, None]],
            "adds_used": 0,
            "max_adds": 2,
            "append_order": "top_to_bottom",
            "append_placement": "new_row",
        },
    )
    assert r_app.status_code == 200
    data = r_app.json()
    assert data["appended_sequence"] == [2, 3, 1, 4]
    assert data["grid"][1] == [1, 4, None, None]
    assert data["grid"][2] == [2, 3, 1, 4]

    # Solve 2..3 / 1..4 with top_to_bottom
    r_solve_top = client.post(
        "/api/solver/solve",
        json={
            "board_text": "2..3\n1..4",
            "max_adds": 2,
            "append_order": "top_to_bottom",
            "append_placement": "after_last_number",
        },
    )
    assert r_solve_top.status_code == 200
    solved = r_solve_top.json()
    assert solved["status"] == "solved"
    assert solved["append_order"] == "top_to_bottom"
    assert any(
        s["action"] == "add_numbers" and s["appended_sequence"] == [2, 3, 1, 4]
        for s in solved["steps"]
    )


def test_api_match_marks_used_footprint_and_append_never_overwrites_used():
    client = TestClient(app)
    r_m = client.post(
        "/api/engine/match",
        json={
            "grid": [[1, 2, 3, 4], [5, 7, 6, 8]],
            "pos1": [0, 3],
            "pos2": [1, 2],
            "adds_used": 0,
            "max_adds": 3,
        },
    )
    assert r_m.status_code == 200
    m_data = r_m.json()
    assert m_data["used"][0][3] is True
    assert m_data["used"][1][2] is True

    r_a = client.post(
        "/api/engine/append",
        json={
            "grid": m_data["grid"],
            "used": m_data["used"],
            "adds_used": 0,
            "max_adds": 3,
            "append_order": "bottom_to_top",
            "append_placement": "after_last_number",
        },
    )
    assert r_a.status_code == 200
    a_data = r_a.json()
    # (0,3) was USED so row 123. was NOT overwritten at col 3
    assert a_data["board_text"] == "23..\n5781\n123.\n57.8"
