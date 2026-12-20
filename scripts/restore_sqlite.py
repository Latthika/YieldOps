"""Restore an integrity-checked SQLite snapshot while the service is stopped."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_SRC = str(Path(__file__).resolve().parents[1] / "src")
if PROJECT_SRC not in sys.path:
    sys.path.insert(0, PROJECT_SRC)

from yieldops.storage.sqlite_restore import restore_sqlite_database  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backup", required=True, help="Verified SQLite snapshot")
    parser.add_argument("--destination", required=True, help="Database path to replace")
    parser.add_argument(
        "--confirm-service-stopped",
        action="store_true",
        help="Required acknowledgement that no process has the database open",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Replace the destination after making a rollback snapshot",
    )
    arguments = parser.parse_args()
    destination, rollback = restore_sqlite_database(
        arguments.backup,
        arguments.destination,
        service_stopped=arguments.confirm_service_stopped,
        overwrite=arguments.overwrite,
    )
    print(f"Restored and integrity-checked: {destination}")
    if rollback is not None:
        print(f"Pre-restore rollback snapshot: {rollback}")


if __name__ == "__main__":
    main()
