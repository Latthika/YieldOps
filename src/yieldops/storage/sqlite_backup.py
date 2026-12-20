"""Create a consistent SQLite snapshot using SQLite's online backup API."""

from __future__ import annotations

import os
import sqlite3
import tempfile
from pathlib import Path


def backup_sqlite_database(
    source_path: str | Path,
    destination_path: str | Path,
    *,
    overwrite: bool = False,
) -> Path:
    """Snapshot a SQLite database, including committed WAL content, and validate it."""
    source = Path(source_path).expanduser().resolve(strict=True)
    requested_destination = Path(destination_path).expanduser()
    destination = requested_destination.parent.resolve() / requested_destination.name
    same_existing_file = destination.exists() and os.path.samefile(source, destination)
    if source == destination or same_existing_file:
        raise ValueError("source and destination must be different files")
    if destination.exists() and not overwrite:
        raise FileExistsError(destination)

    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(
        prefix=f".{destination.name}.", suffix=".tmp", dir=destination.parent
    )
    os.close(fd)
    temporary = Path(temporary_name)
    try:
        source_db = sqlite3.connect(source, timeout=10)
        backup_db = sqlite3.connect(temporary, timeout=10)
        try:
            source_db.backup(backup_db)
            result = backup_db.execute("PRAGMA integrity_check").fetchone()
            if result != ("ok",):
                raise sqlite3.DatabaseError(f"backup integrity check failed: {result}")
        finally:
            backup_db.close()
            source_db.close()
        if overwrite:
            os.replace(temporary, destination)
        else:
            os.link(temporary, destination)
            temporary.unlink()
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    return destination
