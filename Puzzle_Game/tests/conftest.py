"""Ensure Puzzle_Game package root is on sys.path for pytest."""

from __future__ import annotations

import sys
from pathlib import Path

HUB_ROOT = Path(__file__).resolve().parent.parent
if str(HUB_ROOT) not in sys.path:
    sys.path.insert(0, str(HUB_ROOT))
