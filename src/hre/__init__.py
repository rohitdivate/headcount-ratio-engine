"""Deterministic workforce planning."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent
if not (ROOT / "templates").exists():
    ROOT = ROOT.parents[1]
SCOPE = "Cash comp only, excludes SBC"
ORG = ("company", "division", "department", "team")
