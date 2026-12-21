"""Check tracked files for common accidental publication hazards."""

import re
import subprocess
from pathlib import Path

PRIVATE_PARTS = {
    ".terraform",
    ".venv",
    ".cache",
    ".tools",
    "__pycache__",
    ".pytest_cache",
    "learning_package",
    "private-learning",
    "private-reviews",
    "private-experiments",
    "release-audit",
    "models",
    "backups",
}
PRIVATE_SUFFIXES = (
    ".tfstate",
    ".tfplan",
    ".tfvars",
    ".tfvars.json",
    ".plan",
    ".sqlite",
    ".sqlite3",
    ".db",
    ".safetensors",
    ".gguf",
    ".pem",
    ".key",
)
SECRET_PATTERNS = (
    re.compile(rb"sk-ant-[A-Za-z0-9_-]{24,}"),
    re.compile(rb"gh[pousr]_[A-Za-z0-9]{30,}"),
    re.compile(rb"github_pat_[A-Za-z0-9_]{40,}"),
    re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
)


def problems(path: Path, content: bytes) -> list[str]:
    """Return categories only, so diagnostics never expose a secret."""
    issues = []
    if (
        set(path.parts) & PRIVATE_PARTS
        or path.name.startswith(".env")
        and path.name != ".env.example"
        or path.name.endswith(PRIVATE_SUFFIXES)
        or ".tfstate." in path.name
    ):
        issues.append("private artifact")
    if any(pattern.search(content) for pattern in SECRET_PATTERNS):
        issues.append("possible credential")
    return issues


def main() -> int:
    paths = subprocess.check_output(["git", "ls-files", "-z"]).split(b"\0")
    failures = []
    for raw in filter(None, paths):
        path = Path(raw.decode())
        if not path.is_file():
            continue
        failures.extend(
            f"{path}: {issue}" for issue in problems(path, path.read_bytes())
        )
    if failures:
        print("\n".join(failures))
        return 1
    print("Tracked-file publication checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
