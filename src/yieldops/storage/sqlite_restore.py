"""Restore a verified SQLite snapshot to a stopped local service database."""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from yieldops.storage.sqlite_backup import backup_sqlite_database


def restore_sqlite_database(
    backup_path: str | Path,
    destination_path: str | Path,
    *,
    service_stopped: bool,
    overwrite: bool = False,
) -> tuple[Path, Path | None]:
    """Restore a snapshot and return the target plus any pre-restore rollback copy.

    This operation cannot detect other processes holding the database open. Callers
    must explicitly confirm the service is stopped before replacing files and WAL
    sidecars.
    """
    if not service_stopped:
        raise RuntimeError("confirm the service is stopped before restoring SQLite")

    source = Path(backup_path).expanduser().resolve(strict=True)
    requested_destination = Path(destination_path).expanduser()
    destination = requested_destination.parent.resolve() / requested_destination.name
    same_existing_file = destination.exists() and os.path.samefile(source, destination)
    if source == destination or same_existing_file:
        raise ValueError("backup and destination must be different files")
    exists = destination.exists()
    if exists and not overwrite:
        raise FileExistsError(destination)

    destination.parent.mkdir(parents=True, exist_ok=True)
    staged = destination.with_name(f".{destination.name}.{uuid4().hex}.restore")
    rollback: Path | None = None
    try:
        backup_sqlite_database(source, staged)
        if exists:
            timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            rollback = destination.with_name(
                f"{destination.name}.pre-restore-{timestamp}-{uuid4().hex[:8]}"
            )
            backup_sqlite_database(destination, rollback)

        for suffix in ("-wal", "-shm", "-journal"):
            Path(f"{destination}{suffix}").unlink(missing_ok=True)
        os.replace(staged, destination)

        with sqlite3.connect(destination) as restored:
            integrity = restored.execute("PRAGMA integrity_check").fetchone()
        if integrity != ("ok",):
            raise sqlite3.DatabaseError(
                f"restored database integrity check failed: {integrity}"
            )
        return destination, rollback
    except Exception as restore_error:
        staged.unlink(missing_ok=True)
        if rollback is not None and rollback.exists():
            recovery = destination.with_name(
                f".{destination.name}.{uuid4().hex}.rollback"
            )
            try:
                backup_sqlite_database(rollback, recovery)
                for suffix in ("-wal", "-shm", "-journal"):
                    Path(f"{destination}{suffix}").unlink(missing_ok=True)
                os.replace(recovery, destination)
            except Exception as rollback_error:
                recovery.unlink(missing_ok=True)
                raise RuntimeError(
                    f"restore failed ({restore_error!r}); automatic rollback also failed. "
                    f"The rollback snapshot is preserved at {rollback}"
                ) from rollback_error
        elif not exists:
            destination.unlink(missing_ok=True)
            for suffix in ("-wal", "-shm", "-journal"):
                Path(f"{destination}{suffix}").unlink(missing_ok=True)
        raise
