"""Durable request reservations. A reserved request is never retried automatically."""

import json
import math
import sqlite3
from collections.abc import Callable
from pathlib import Path


class ExperimentLedger:
    """Reserve before sending; interrupted attempts remain blocked on restart."""

    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, timeout=10)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS budgets (
                experiment TEXT PRIMARY KEY, cap REAL NOT NULL, max_attempts INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS attempts (
                experiment TEXT NOT NULL, item TEXT NOT NULL, model TEXT NOT NULL,
                reserved REAL NOT NULL, status TEXT NOT NULL, result TEXT,
                PRIMARY KEY (experiment, item, model)
            );
        """)

    def reserve(
        self,
        experiment: str,
        item: str,
        model: str,
        amount: float,
        cap: float,
        max_attempts: int,
    ) -> None:
        """Atomically enforce fixed budget, request count and unique request key."""
        if not all(math.isfinite(x) and x > 0 for x in (amount, cap)):
            raise ValueError("positive finite reservation and cap required")
        if not all((experiment, item, model)) or max_attempts < 1:
            raise ValueError("valid identifiers and request limit required")
        try:
            self.db.execute("BEGIN IMMEDIATE")
            self.db.execute(
                "INSERT OR IGNORE INTO budgets VALUES (?, ?, ?)",
                (experiment, cap, max_attempts),
            )
            budget = self.db.execute(
                "SELECT cap, max_attempts FROM budgets WHERE experiment=?",
                (experiment,),
            ).fetchone()
            if budget != (cap, max_attempts):
                raise ValueError("cannot change an existing experiment budget")
            spent, count = self.db.execute(
                "SELECT COALESCE(SUM(reserved), 0), COUNT(*) FROM attempts WHERE experiment=?",
                (experiment,),
            ).fetchone()
            if spent + amount > cap or count >= max_attempts:
                raise ValueError("experiment budget or request limit exceeded")
            self.db.execute(
                "INSERT INTO attempts VALUES (?, ?, ?, ?, 'reserved', NULL)",
                (experiment, item, model, amount),
            )
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise

    def finish(
        self,
        experiment: str,
        item: str,
        model: str,
        status: str,
        result: dict | None = None,
    ) -> None:
        if status not in {"complete", "failed", "uncertain"}:
            raise ValueError("invalid status")
        with self.db:
            cursor = self.db.execute(
                "UPDATE attempts SET status=?, result=? WHERE experiment=? AND item=? AND model=? AND status='reserved'",
                (
                    status,
                    json.dumps(result) if result is not None else None,
                    experiment,
                    item,
                    model,
                ),
            )
            if cursor.rowcount != 1:
                raise ValueError("no active reservation")

    def completed(self, experiment: str, item: str, model: str) -> dict | None:
        row = self.db.execute(
            "SELECT status, result FROM attempts WHERE experiment=? AND item=? AND model=?",
            (experiment, item, model),
        ).fetchone()
        if row is None:
            return None
        if row[0] != "complete" or row[1] is None:
            raise ValueError("prior attempt requires manual review; refusing repeat")
        return json.loads(row[1])

    def run_once(
        self,
        experiment: str,
        item: str,
        model: str,
        amount: float,
        cap: float,
        max_attempts: int,
        call: Callable[[], dict],
    ) -> dict:
        """Execute an injected provider call once. Never retries an uncertain request."""
        budget = self.db.execute(
            "SELECT cap, max_attempts FROM budgets WHERE experiment=?", (experiment,)
        ).fetchone()
        if budget is not None and budget != (cap, max_attempts):
            raise ValueError("cannot change an existing experiment budget")
        existing = self.completed(experiment, item, model)
        if existing is not None:
            return existing
        self.reserve(experiment, item, model, amount, cap, max_attempts)
        try:
            result = call()
            self.finish(experiment, item, model, "complete", result)
            return result
        except BaseException:
            self.finish(experiment, item, model, "uncertain")
            raise

    def close(self) -> None:
        self.db.close()
