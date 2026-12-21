"""One additional authorized request, recorded alongside the original ledger."""

import math
import sqlite3
from pathlib import Path

AUTHORIZATION = "v02-nonstream-20261221"
ADDITIONAL_CAP_USD = 0.005


class AuthorizationUnavailable(RuntimeError):
    """The prior ledger or the separate authorization cannot be used."""


def reserve_once(path: Path, model: str, amount: float) -> None:
    """Atomically consume the authorization before sending any request."""
    if (
        not path.is_file()
        or not math.isfinite(amount)
        or not 0 < amount <= ADDITIONAL_CAP_USD
    ):
        raise AuthorizationUnavailable("invalid_reservation")
    with sqlite3.connect(path) as db:
        db.execute("BEGIN IMMEDIATE")
        original = db.execute(
            "SELECT model, cap, attempts, reserved FROM budget WHERE id=1"
        ).fetchone()
        if not original or original[:3] != (model, 0.05, 2):
            raise AuthorizationUnavailable("unexpected_original_ledger")
        if original[3] + amount > original[1]:
            raise AuthorizationUnavailable("cumulative_cap_exceeded")
        db.execute("""CREATE TABLE IF NOT EXISTS additional_authorizations (
            authorization TEXT PRIMARY KEY, model TEXT NOT NULL, cap REAL NOT NULL,
            attempts INTEGER NOT NULL, reserved REAL NOT NULL
        )""")
        if db.execute(
            "SELECT 1 FROM additional_authorizations WHERE authorization=?",
            (AUTHORIZATION,),
        ).fetchone():
            raise AuthorizationUnavailable("authorization_consumed")
        db.execute(
            "INSERT INTO additional_authorizations VALUES (?, ?, ?, 1, ?)",
            (AUTHORIZATION, model, ADDITIONAL_CAP_USD, amount),
        )
