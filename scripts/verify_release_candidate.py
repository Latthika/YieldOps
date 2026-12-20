"""Verify the local release manifest and basic publication hygiene."""

import argparse
import hashlib
import json
import re
from pathlib import Path

FORBIDDEN_PARTS = {
    ".git",
    ".venv",
    ".tools",
    ".cache",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
}
SECRET_PATTERNS = (
    re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(rb"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
    re.compile(rb"\bAKIA[0-9A-Z]{16}\b"),
)


def verify(candidate: Path, manifest: Path) -> list[str]:
    """Return findings without printing file contents or credential values."""
    expected = json.loads(manifest.read_text())["sha256_by_path"]
    actual = {}
    findings = []
    for path in sorted(candidate.rglob("*")):
        relative = path.relative_to(candidate)
        if path.is_symlink():
            findings.append(f"symlink: {relative}")
            continue
        if not path.is_file():
            continue
        name = relative.as_posix()
        if (
            any(
                part in FORBIDDEN_PARTS or part.endswith(".egg-info")
                for part in relative.parts
            )
            or (path.name.startswith(".env") and path.name != ".env.example")
            or path.suffix.lower()
            in {
                ".pem",
                ".key",
                ".db",
                ".sqlite",
                ".sqlite3",
                ".gguf",
                ".safetensors",
                ".pyc",
            }
        ):
            findings.append(f"excluded file: {name}")
        data = path.read_bytes()
        if any(pattern.search(data) for pattern in SECRET_PATTERNS):
            findings.append(f"possible credential: {name}")
        actual[name] = hashlib.sha256(data).hexdigest()
        if path.suffix == ".md":
            for link in re.findall(r"!?\[[^\]]*\]\(([^)]+)\)", data.decode()):
                target = link.split("#", 1)[0]
                if target and "://" not in target and not target.startswith("mailto:"):
                    resolved = (path.parent / target).resolve()
                    if (
                        not resolved.is_relative_to(candidate.resolve())
                        or not resolved.exists()
                    ):
                        findings.append(
                            f"broken or external local link: {name} -> {target}"
                        )
    for name in sorted(expected.keys() | actual.keys()):
        if expected.get(name) != actual.get(name):
            findings.append(f"manifest mismatch: {name}")
    return findings


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    findings = verify(args.candidate, args.manifest)
    if findings:
        for finding in findings:
            print(finding)
        raise SystemExit(1)
    print("Release manifest and basic hygiene checks passed")


if __name__ == "__main__":
    main()
