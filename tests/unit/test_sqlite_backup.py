import sqlite3
from pathlib import Path

import pytest

from yieldops.storage import sqlite_restore
from yieldops.storage.sqlite_backup import backup_sqlite_database
from yieldops.storage.sqlite_restore import restore_sqlite_database


def test_backup_captures_committed_wal_data_and_passes_integrity_check(tmp_path):
    source = tmp_path / "source.sqlite3"
    destination = tmp_path / "backup" / "snapshot.sqlite3"
    with sqlite3.connect(source) as database:
        database.execute("PRAGMA journal_mode=WAL")
        database.execute("CREATE TABLE events (value TEXT NOT NULL)")
        database.execute("INSERT INTO events VALUES ('committed-in-wal')")
    backup_sqlite_database(source, destination)

    with sqlite3.connect(destination) as backup:
        assert backup.execute("SELECT value FROM events").fetchall() == [
            ("committed-in-wal",)
        ]
        assert backup.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    restored = tmp_path / "restored.sqlite3"
    backup_sqlite_database(destination, restored)
    with sqlite3.connect(restored) as database:
        assert database.execute("SELECT value FROM events").fetchall() == [
            ("committed-in-wal",)
        ]


def test_backup_refuses_overwrite_unless_explicitly_enabled(tmp_path):
    source = tmp_path / "source.sqlite3"
    destination = tmp_path / "snapshot.sqlite3"
    with sqlite3.connect(source) as database:
        database.execute("CREATE TABLE entries (value INTEGER)")
        database.execute("INSERT INTO entries VALUES (1)")
    backup_sqlite_database(source, destination)
    with pytest.raises(FileExistsError):
        backup_sqlite_database(source, destination)

    with sqlite3.connect(source) as database:
        database.execute("INSERT INTO entries VALUES (2)")
    backup_sqlite_database(source, destination, overwrite=True)
    with sqlite3.connect(destination) as backup:
        assert backup.execute(
            "SELECT value FROM entries ORDER BY value"
        ).fetchall() == [
            (1,),
            (2,),
        ]


def test_backup_rejects_identical_paths_and_missing_source(tmp_path):
    source = tmp_path / "source.sqlite3"
    with sqlite3.connect(source):
        pass
    with pytest.raises(ValueError):
        backup_sqlite_database(source, source)
    with pytest.raises(FileNotFoundError):
        backup_sqlite_database(tmp_path / "missing.sqlite3", tmp_path / "out.sqlite3")


def test_restore_requires_stopped_service_and_preserves_rollback_snapshot(tmp_path):
    snapshot = tmp_path / "snapshot.sqlite3"
    active = tmp_path / "active.sqlite3"
    with sqlite3.connect(snapshot) as database:
        database.execute("CREATE TABLE values_table (value TEXT)")
        database.execute("INSERT INTO values_table VALUES ('from-snapshot')")
    with sqlite3.connect(active) as database:
        database.execute("CREATE TABLE values_table (value TEXT)")
        database.execute("INSERT INTO values_table VALUES ('before-restore')")
    with pytest.raises(RuntimeError, match="service is stopped"):
        restore_sqlite_database(snapshot, active, service_stopped=False, overwrite=True)
    with pytest.raises(FileExistsError):
        restore_sqlite_database(snapshot, active, service_stopped=True)

    stale_wal = Path(f"{active}-wal")
    stale_shm = Path(f"{active}-shm")
    stale_wal.write_text("stale sidecar")
    stale_shm.write_text("stale sidecar")
    restored_path, rollback_path = restore_sqlite_database(
        snapshot, active, service_stopped=True, overwrite=True
    )
    assert restored_path == active
    assert rollback_path is not None and rollback_path.is_file()
    assert not stale_wal.exists() and not stale_shm.exists()
    with sqlite3.connect(active) as database:
        assert database.execute("SELECT value FROM values_table").fetchall() == [
            ("from-snapshot",)
        ]
    with sqlite3.connect(rollback_path) as database:
        assert database.execute("SELECT value FROM values_table").fetchall() == [
            ("before-restore",)
        ]


def test_restore_recovers_original_database_if_final_replacement_fails(
    tmp_path, monkeypatch
):
    snapshot = tmp_path / "snapshot.sqlite3"
    active = tmp_path / "active.sqlite3"
    for path, value in ((snapshot, "new"), (active, "existing")):
        with sqlite3.connect(path) as database:
            database.execute("CREATE TABLE values_table (value TEXT)")
            database.execute("INSERT INTO values_table VALUES (?)", (value,))

    real_replace = sqlite_restore.os.replace
    failed_once = False

    def fail_first_replace(source, destination):
        nonlocal failed_once
        if destination == active and not failed_once:
            failed_once = True
            raise OSError("simulated final rename failure")
        return real_replace(source, destination)

    monkeypatch.setattr(sqlite_restore.os, "replace", fail_first_replace)
    with pytest.raises(OSError, match="simulated final rename failure"):
        restore_sqlite_database(snapshot, active, service_stopped=True, overwrite=True)
    with sqlite3.connect(active) as database:
        assert database.execute("SELECT value FROM values_table").fetchall() == [
            ("existing",)
        ]
