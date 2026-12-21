import sqlite3

import pytest

from scripts.nonstream_authorization import AuthorizationUnavailable, reserve_once


def test_authorization_preserves_original_ledger_and_is_single_use(tmp_path):
    path = tmp_path / "budget.sqlite3"
    with sqlite3.connect(path) as db:
        db.execute(
            "CREATE TABLE budget (id INTEGER PRIMARY KEY, model TEXT, cap REAL, attempts INTEGER, reserved REAL)"
        )
        db.execute("INSERT INTO budget VALUES (1, 'model', 0.05, 2, 0.002713)")
    reserve_once(path, "model", 0.0015)
    with pytest.raises(AuthorizationUnavailable, match="authorization_consumed"):
        reserve_once(path, "model", 0.0015)
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT attempts, reserved FROM budget").fetchone() == (
            2,
            0.002713,
        )
        assert db.execute(
            "SELECT attempts, reserved FROM additional_authorizations"
        ).fetchone() == (1, 0.0015)


def test_authorization_rejects_missing_ledger_and_excess_cost(tmp_path):
    with pytest.raises(AuthorizationUnavailable):
        reserve_once(tmp_path / "missing.sqlite3", "model", 0.001)
    with pytest.raises(AuthorizationUnavailable):
        reserve_once(tmp_path / "missing.sqlite3", "model", 0.006)
