"""Unit tests for PuzzleSolver and SolutionPlayer (Cases 17, 18 + optimization & replay)."""

from __future__ import annotations

from app.engine import BoardManager, PuzzleSolver, ScoringConfig, SolutionPlayer


def test_17_solver_finds_solution_for_2_3_and_1_4_example():
    board = BoardManager.from_text(
        "2..3\n"
        "1..4"
    )
    # Needs at least 1 add (1423) to solve.
    res_no_add = PuzzleSolver.solve(board, max_adds=0)
    assert res_no_add.status == "unsolvable"
    assert res_no_add.solvable is False

    res = PuzzleSolver.solve(board, max_adds=5, optimization_target="fewest_adds")
    assert res.status == "solved"
    assert res.solvable is True
    assert res.adds_used == 1
    assert any(
        step["action"] == "add_numbers" and step["appended_sequence"] == [1, 4, 2, 3]
        for step in res.steps
    )
    assert res.steps[-1]["remaining_after"] == 0
    assert res.final_score > 0


def test_solver_optimization_targets_fewest_adds_vs_fewest_moves_vs_highest_score():
    # Board solvable immediately in 0 adds, or could also add numbers
    board = BoardManager.from_text(
        "19\n"
        "55"
    )
    res_adds = PuzzleSolver.solve(board, max_adds=2, optimization_target="fewest_adds")
    assert res_adds.status == "solved"
    assert res_adds.adds_used == 0
    assert res_adds.total_steps == 2

    res_moves = PuzzleSolver.solve(board, max_adds=2, optimization_target="fewest_moves")
    assert res_moves.status == "solved"
    assert res_moves.total_steps == 2

    res_score = PuzzleSolver.solve(
        board,
        max_adds=1,
        scoring_config=ScoringConfig(pair_base_score=20, score_multiplier=2.0),
        optimization_target="highest_score",
    )
    assert res_score.status == "solved"
    assert res_score.final_score >= res_moves.final_score


def test_solver_proven_unsolvable_without_hitting_limits():
    # 1, 2, 4, 8 with 0 adds: parity buckets {1,9}=1 (odd) -> proven unsolvable cleanly
    board = BoardManager.from_text(
        "12\n"
        "48"
    )
    res = PuzzleSolver.solve(board, max_adds=0)
    assert res.status == "unsolvable"
    assert res.solvable is False
    assert res.limit_hit is None
    assert "KHÔNG" in res.message or "không" in res.message.lower()


def test_18_solver_distinguishes_resource_limit_from_proven_unsolvable():
    # Larger board with tiny max_states limit so search hits max_states before finishing
    board = BoardManager.from_text(
        "1234\n"
        "5678\n"
        "9123\n"
        "4567"
    )
    res = PuzzleSolver.solve(board, max_adds=3, max_states=1, timeout_seconds=5.0)
    assert res.status == "limit_reached"
    assert res.solvable is None
    assert res.limit_hit == "max_states"
    assert "không kết luận" in res.message.lower()


def test_solution_player_step_by_step_navigation():
    board = BoardManager.from_text(
        "2..3\n"
        "1..4"
    )
    res = PuzzleSolver.solve(board, max_adds=2, optimization_target="fewest_adds")
    assert res.status == "solved"

    player = SolutionPlayer.from_solver_result(res)
    s0 = player.get_state()
    assert s0["step_index"] == 0
    assert s0["is_start"] is True
    assert s0["board"] == [[2, None, None, 3], [1, None, None, 4]]

    s1 = player.next_step()
    assert s1["step_index"] == 1
    assert s1["current_step"] is not None

    s_back = player.prev_step()
    assert s_back["step_index"] == 0
    assert s_back["board"] == s0["board"]

    s_end = player.jump_to(player.total_steps)
    assert s_end["is_end"] is True
    assert s_end["board"] == []

    s_reset = player.reset()
    assert s_reset["step_index"] == 0
