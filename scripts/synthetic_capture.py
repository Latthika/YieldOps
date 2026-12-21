"""Opt in local capture for fixed synthetic benchmark output only."""

import os
from pathlib import Path


def capture_synthetic(directory: Path, request_id: str, text: str) -> Path:
    """Create a private, exclusive file under a caller selected debug directory."""
    from uuid import UUID

    name = str(UUID(request_id)) + ".txt"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    if directory.is_symlink() or directory.stat().st_mode & 0o077:
        raise ValueError("capture directory must be private")
    path = directory / name
    fd = os.open(
        path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600
    )
    with os.fdopen(fd, "w", encoding="utf-8") as output:
        output.write(text)
    return path
