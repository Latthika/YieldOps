"""Persistent conservative budget for the two-call live smoke test."""

import math
import sqlite3
from pathlib import Path


class BudgetExceeded(RuntimeError):
    """The approved request count or spending reservation was exhausted."""


class BenchmarkBudget:
    def __init__(self, path: Path, model: str, cap: float) -> None:
        if not math.isfinite(cap) or cap <= 0:
            raise ValueError("invalid spending cap")
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with sqlite3.connect(path) as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "CREATE TABLE IF NOT EXISTS budget (id INTEGER PRIMARY KEY CHECK(id=1), model TEXT NOT NULL, cap REAL NOT NULL, attempts INTEGER NOT NULL, reserved REAL NOT NULL)"
            )
            db.execute(
                "INSERT OR IGNORE INTO budget VALUES (1, ?, ?, 0, 0)", (model, cap)
            )
            existing = db.execute("SELECT model, cap FROM budget WHERE id=1").fetchone()
            if existing != (model, cap):
                raise ValueError("ledger model or cap differs from the approved budget")

    def reserve(
        self,
        amount: float,
        *,
        max_attempts: int = 2,
        expected_attempts: int | None = None,
    ) -> None:
        if not math.isfinite(amount) or amount <= 0:
            raise ValueError("invalid reservation")
        with sqlite3.connect(self.path) as db:
            db.execute("BEGIN IMMEDIATE")
            cap, attempts, reserved = db.execute(
                "SELECT cap, attempts, reserved FROM budget WHERE id=1"
            ).fetchone()
            if (
                attempts >= max_attempts
                or (expected_attempts is not None and attempts != expected_attempts)
                or reserved + amount > cap
            ):
                raise BudgetExceeded("approved_budget_exhausted")
            db.execute(
                "UPDATE budget SET attempts=attempts+1, reserved=reserved+? WHERE id=1",
                (amount,),
            )

    def snapshot(self) -> dict:
        with sqlite3.connect(self.path) as db:
            cap, attempts, reserved = db.execute(
                "SELECT cap, attempts, reserved FROM budget WHERE id=1"
            ).fetchone()
        return {"cap_usd": cap, "attempts": attempts, "reserved_usd": reserved}
