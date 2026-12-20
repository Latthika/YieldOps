"""Create and validate an online SQLite backup."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_SRC = str(Path(__file__).resolve().parents[1] / "src")
if PROJECT_SRC not in sys.path:
    sys.path.insert(0, PROJECT_SRC)

from yieldops.storage.sqlite_backup import backup_sqlite_database  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source", required=True, help="SQLite database file to back up"
    )
    parser.add_argument("--destination", required=True, help="New snapshot path")
    parser.add_argument(
        "--overwrite", action="store_true", help="Replace an existing snapshot"
    )
    arguments = parser.parse_args()
    destination = backup_sqlite_database(
        arguments.source, arguments.destination, overwrite=arguments.overwrite
    )
    print(f"Backup written and integrity-checked: {destination}")


if __name__ == "__main__":
    main()
