"""Phase 4 Tests: Creator Validation, Generator (Random & Logic Solvable), Persistence, Concurrency & UI."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from app.engine import (
    BoardGenerator,
    BoardModel,
    FirstClickMode,
    GameplaySessionManager,
    GenerationMode,
    GeneratorConfig,
    InvalidMoveError,
    check_zero_guess_logic_solvable,
    validate_creator_board,
)
from app.main import app


def test_logic_solvable_checker_rejects_fifty_fifty_guess_and_accepts_deterministic():
    # 2x3 board with mine at (0, 2) and (1, 2)? Wait: create a genuine 50/50 ambiguity:
    # Row 0: [safe(0,0), mine/unknown] -> mines at (0, 2) and (1, 1)? Let's craft an explicit 50/50:
    # 2x2 with 1 mine at (1, 1), start at (0, 0): (0,0) shows 1 and touches (0,1), (1,0), (1,1) -> ambiguous 3-way.
    ambiguous = BoardModel(2, 2, 1, mine_positions=[(1, 1)])
    v_amb = check_zero_guess_logic_solvable(ambiguous, (0, 0))
    assert v_amb["logicSolvable"] is False
    assert v_amb["reason"] == "LOGIC_STUCK"

    # Deterministic 4x4 with corner mine at (3, 3), start at (0, 0) -> single 0-flood-fill + 1-cell win
    det = BoardModel(4, 4, 1, mine_positions=[(3, 3)])
    v_det = check_zero_guess_logic_solvable(det, (0, 0))
    assert v_det["logicSolvable"] is True
    assert v_det["reason"] == "SOLVED_NO_GUESS"


def test_generator_classic_random_and_logic_solvable_with_resource_caps():
    # Reproducible CLASSIC_RANDOM
    cfg_rand = GeneratorConfig(
        width=9,
        height=9,
        mine_count=10,
        mode=GenerationMode.CLASSIC_RANDOM,
        first_click_mode=FirstClickMode.SAFE_ZERO_REGION,
        seed=42,
        start_cell=(4, 4),
    )
    g1 = BoardGenerator.generate(cfg_rand)
    g2 = BoardGenerator.generate(cfg_rand)
    assert g1["status"] == "GENERATED"
    assert g1["minePositions"] == g2["minePositions"]

    # LOGIC_SOLVABLE 9x9 / 10 mines generates cleanly and passes zero-guess verification
    cfg_logic = GeneratorConfig(
        width=9,
        height=9,
        mine_count=10,
        mode=GenerationMode.LOGIC_SOLVABLE,
        first_click_mode=FirstClickMode.SAFE_ZERO_REGION,
        seed=100,
        start_cell=(4, 4),
        max_attempts=100,
        timeout_seconds=3.0,
    )
    gl = BoardGenerator.generate(cfg_logic)
    assert gl["status"] == "GENERATED"
    assert gl["logicSolvable"] is True
    assert 1 <= gl["attemptsUsed"] <= 100
    assert len(gl["minePositions"]) == 10

    bm = BoardModel(9, 9, 10, mine_positions=gl["minePositions"])
    assert bm.get_adjacent_mine_count(4, 4) == 0
    assert check_zero_guess_logic_solvable(bm, (4, 4))["logicSolvable"] is True

    # Impossible SAFE_ZERO_REGION space fails cleanly instead of lying or downgrading
    cfg_imp = GeneratorConfig(
        width=3,
        height=3,
        mine_count=7,
        mode=GenerationMode.LOGIC_SOLVABLE,
        first_click_mode=FirstClickMode.SAFE_ZERO_REGION,
        start_cell=(1, 1),
    )
    gi = BoardGenerator.generate(cfg_imp)
    assert gi["status"] == "GENERATION_FAILED"
    assert gi["reason"] == "INSUFFICIENT_SPACE_FOR_SAFE_ZERO_REGION"


def test_creator_validation_fixed_published_vs_remix_policy():
    # Published fixed level without startCell is rejected
    v1 = validate_creator_board(
        width=5,
        height=5,
        mine_count=2,
        mine_positions=[[0, 4], [4, 4]],
        start_cell=None,
        published=True,
    )
    assert v1["valid"] is False

    # Published fixed level cannot enable allowFirstClickRelocation
    v2 = validate_creator_board(
        width=5,
        height=5,
        mine_count=2,
        mine_positions=[[0, 4], [4, 4]],
        start_cell=[0, 0],
        published=True,
        allow_first_click_relocation=True,
    )
    assert v2["valid"] is False

    # Published fixed level with SAFE_ZERO_REGION where startCell has neighbor mine is rejected (never silently downgraded)
    v3 = validate_creator_board(
        width=5,
        height=5,
        mine_count=1,
        mine_positions=[[1, 1]],
        start_cell=[0, 0],
        first_click_mode=FirstClickMode.SAFE_ZERO_REGION,
        published=True,
    )
    assert v3["valid"] is False


def test_api_creator_workflow_persistence_and_preview_isolation(monkeypatch, tmp_path):
    monkeypatch.setenv("MINESWEEPER_DATA_DIR", str(tmp_path))
    client = TestClient(app)

    # 1. Generate LOGIC_SOLVABLE map via API
    r_gen = client.post(
        "/api/creator/generate",
        json={
            "width": 7,
            "height": 7,
            "mineCount": 6,
            "mode": "LOGIC_SOLVABLE",
            "firstClickMode": "SAFE_ZERO_REGION",
            "seed": 5,
            "startCell": [3, 3],
            "maxAttempts": 100,
            "timeoutSeconds": 3.0,
        },
    )
    assert r_gen.status_code == 200
    gen = r_gen.json()
    assert gen["status"] == "GENERATED"
    assert gen["logicSolvable"] is True

    # 2. Save as Fixed Published map
    r_save = client.post(
        "/api/creator/maps",
        json={
            "id": "demo-logic-7x7",
            "name": "Demo Logic 7x7",
            "description": "Created in Phase 4",
            "width": 7,
            "height": 7,
            "mineCount": 6,
            "seed": gen["seed"],
            "minePositions": gen["minePositions"],
            "startCell": gen["startCell"],
            "firstClickMode": "SAFE_ZERO_REGION",
            "solvabilityMode": "LOGIC_SOLVABLE",
            "allowFirstClickRelocation": False,
            "published": True,
        },
    )
    assert r_save.status_code == 200
    saved = r_save.json()["map"]
    assert saved["id"] == "demo-logic-7x7"
    assert saved["published"] is True

    # Reject unsafe traversal id
    assert client.get("/api/creator/maps/bad.id").status_code == 400

    # List & Load
    r_list = client.get("/api/creator/maps")
    assert r_list.status_code == 200
    assert [m["id"] for m in r_list.json()["maps"]] == ["demo-logic-7x7"]
    loaded = client.get("/api/creator/maps/demo-logic-7x7").json()["map"]
    assert loaded["minePositions"] == gen["minePositions"]

    # 3. Preview as Fixed Published in Play API -> ground-truth stays hidden during READY/PLAYING!
    r_play_fixed = client.post(
        "/api/play/new",
        json={
            "difficulty": "custom",
            "width": loaded["width"],
            "height": loaded["height"],
            "mineCount": loaded["mineCount"],
            "playMode": "fixed",
            "minePositions": loaded["minePositions"],
            "startCell": loaded["startCell"],
            "firstClickMode": "SAFE_ZERO_REGION",
            "allowFirstClickRelocation": False,
        },
    )
    assert r_play_fixed.status_code == 200
    sid_fixed = r_play_fixed.json()["sessionId"]
    st0 = r_play_fixed.json()["state"]
    assert st0["startCell"] == loaded["startCell"]
    assert st0["allowFirstClickRelocation"] is False
    assert "minePositions" not in st0
    assert all(cell is None for row in st0["adjacentMineCounts"] for cell in row)

    # Opening startCell opens zero region and preserves ground-truth hiding while PLAYING
    sr, sc = loaded["startCell"]
    r_open = client.post(f"/api/play/{sid_fixed}/reveal", json={"row": sr, "col": sc})
    assert r_open.status_code == 200
    st1 = r_open.json()["state"]
    assert st1["adjacentMineCounts"][sr][sc] == 0
    if st1["gameStatus"] == "PLAYING":
        assert "minePositions" not in st1

    # Random playMode must reject caller-supplied minePositions
    r_bad_rand = client.post(
        "/api/play/new",
        json={
            "difficulty": "custom",
            "width": 5,
            "height": 5,
            "mineCount": 1,
            "playMode": "random",
            "minePositions": [[0, 0]],
        },
    )
    assert r_bad_rand.status_code == 400

    # Delete map
    assert client.delete("/api/creator/maps/demo-logic-7x7").status_code == 204
    assert client.get("/api/creator/maps/demo-logic-7x7").status_code == 404


def test_session_manager_concurrency_thread_safety():
    mgr = GameplaySessionManager()
    created = mgr.create_session(difficulty="beginner", seed=17)
    sid = created["sessionId"]

    # Kick off safe first click so flood fill opens center
    mgr.reveal(sid, 4, 4)

    errors: list[Exception] = []

    def worker(idx: int) -> None:
        try:
            # Concurrently read state, toggle different corner cells, and spawn small sessions
            mgr.get_state(sid)
            r, c = 0, idx % 3
            try:
                mgr.mark(sid, r, c, mode="cycle")
            except InvalidMoveError:
                pass
            s2 = mgr.create_session(difficulty="custom", width=4, height=4, mine_count=1, seed=idx)
            mgr.reveal(s2["sessionId"], 0, 0)
        except Exception as exc:  # pragma: no cover - captured for assertion
            errors.append(exc)

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(worker, range(24)))

    assert errors == []
    final_state = mgr.get_state(sid)["state"]
    assert final_state["remainingMineCounter"] == 10 - final_state["flagCount"]


def test_phase4_creator_ui_elements_present():
    client = TestClient(app)
    html = client.get("/").text
    js = client.get("/static/app.js").text

    for marker in (
        'data-view="creator"',
        'id="view-creator"',
        'id="btn-creator-generate"',
        'id="btn-creator-validate"',
        'id="btn-creator-save"',
        'id="btn-creator-preview-fixed"',
        'id="btn-creator-preview-remix"',
        'id="creator-grid"',
        'id="creator-saved-list"',
    ):
        assert marker in html

    # Solver tab exists cleanly for Phase 5–7
    assert 'data-view="solver"' in html
    assert "/api/creator/generate" in js
    assert "/api/creator/maps" in js
