"""Unit tests for LevelManager (CRUD, copy, validation, JSON import/export)."""

from __future__ import annotations

import json
import pytest

from app.engine import LevelManager, LevelNotFoundError, LevelValidationError


def test_level_manager_seeds_defaults_and_crud(tmp_path):
    mgr = LevelManager(storage_dir=tmp_path, seed_defaults=True)
    levels = mgr.list_levels()
    assert len(levels) == 4
    assert {lvl["id"] for lvl in levels} == {"level-1", "level-2", "level-3", "level-4"}

    created = mgr.create_level(
        {
            "id": "custom-99",
            "name": "Custom Test Level",
            "description": "Created by pytest",
            "grid": [[1, 9], [5, 5]],
            "max_adds": 4,
            "max_hints": 2,
            "scoring": {"pair_base_score": 25, "score_multiplier": 1.5, "formula_mode": "standard"},
        }
    )
    assert created["rows"] == 2
    assert created["cols"] == 2
    assert mgr.get_level("custom-99")["max_adds"] == 4

    updated = mgr.update_level(
        "custom-99",
        {
            "id": "custom-99",
            "name": "Updated Custom Level",
            "grid": [[2, 8], [3, 7]],
            "max_adds": 1,
            "scoring": {"pair_base_score": 50, "formula_mode": "flat"},
        },
    )
    assert updated["name"] == "Updated Custom Level"
    assert updated["max_adds"] == 1
    assert updated["scoring"]["pair_base_score"] == 50

    copied = mgr.copy_level("custom-99", new_id="custom-99-copy", new_name="Cloned Level")
    assert copied["id"] == "custom-99-copy"
    assert copied["name"] == "Cloned Level"
    assert copied["grid"] == [[2, 8], [3, 7]]

    mgr.delete_level("custom-99-copy")
    with pytest.raises(LevelNotFoundError):
        mgr.get_level("custom-99-copy")


def test_level_manager_export_import_and_validation(tmp_path):
    mgr = LevelManager(storage_dir=tmp_path, seed_defaults=False)
    mgr.create_level(
        {
            "id": "alpha",
            "name": "Alpha",
            "board_text": "19\n28",
            "max_adds": 2,
        }
    )
    exported = mgr.export_level_json("alpha")
    parsed = json.loads(exported)
    assert parsed["id"] == "alpha"

    # Import conflict rejected without overwrite
    with pytest.raises(LevelValidationError):
        mgr.import_level_json(exported, overwrite=False)

    # Modify ID and import succeeds
    parsed["id"] = "beta"
    imported = mgr.import_level_json(json.dumps(parsed), overwrite=False)
    assert imported["id"] == "beta"

    # Invalid payloads rejected
    with pytest.raises(LevelValidationError):
        mgr.create_level({"id": "bad id!", "name": "X", "grid": [[1, 9]]})
    with pytest.raises(LevelValidationError):
        mgr.create_level({"id": "empty-name", "name": "   ", "grid": [[1, 9]]})
    with pytest.raises(LevelValidationError):
        mgr.create_level({"id": "too-few", "name": "One Cell", "grid": [[5, None]]})
    with pytest.raises(LevelValidationError):
        mgr.create_level({"id": "neg-adds", "name": "Bad Adds", "grid": [[1, 9]], "max_adds": -1})
    with pytest.raises(LevelValidationError):
        mgr.import_level_json("{invalid json")
