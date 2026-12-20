from pathlib import Path

from scripts.verify_daily_plan import verify_plan

ROOT = Path(__file__).resolve().parents[2]


def test_daily_plan_references_exist():
    assert verify_plan(ROOT) == []


def test_daily_plan_detects_missing_day_and_file(tmp_path):
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "DAILY_PLAN.md").write_text(
        "## Day 1 — Example\n**Files to inspect** — `missing.py`\n"
    )
    errors = verify_plan(tmp_path)
    assert any("days must appear" in error for error in errors)
    assert any("missing or external file" in error for error in errors)
    assert any("missing Learning objective" in error for error in errors)
