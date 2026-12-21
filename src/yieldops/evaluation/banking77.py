"""Pinned BANKING77 ingestion and deterministic train/development partitioning."""

import csv
import hashlib
import json
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def normalize(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def protocol() -> dict:
    return json.loads((ROOT / "experiments/quality_v03/protocol.json").read_text())


def read_verified(split: str, cache: Path, config: dict) -> list[dict[str, str]]:
    if split not in {"train", "test"}:
        raise ValueError("unknown split")
    raw = (cache / f"{split}.csv").read_bytes()
    if digest(raw) != config["dataset"][f"{split}_sha256"]:
        raise ValueError("dataset fingerprint mismatch")
    import io

    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    if reader.fieldnames != ["text", "category"]:
        raise ValueError("unexpected CSV columns")
    return list(reader)


def unique_rows(rows: list[dict[str, str]]) -> dict[str, dict[str, str]]:
    unique = {}
    for row in rows:
        key = normalize(row["text"])
        if not key or not row["category"]:
            raise ValueError("empty text or label")
        if key in unique and unique[key]["category"] != row["category"]:
            raise ValueError("conflicting duplicate labels")
        unique.setdefault(key, row)
    return unique


def development_split(rows: list[dict[str, str]], seed: int) -> tuple[list, list]:
    unique = unique_rows(rows)
    grouped: dict[str, list] = {}
    for key, row in unique.items():
        grouped.setdefault(row["category"], []).append((key, row))
    train, dev = [], []
    for label in sorted(grouped):
        ordered = sorted(
            grouped[label], key=lambda pair: digest(f"{seed}:{pair[0]}".encode())
        )
        n = max(1, len(ordered) // 5)
        dev.extend(row for _, row in ordered[:n])
        train.extend(row for _, row in ordered[n:])
    return train, dev


def stratified_sample(rows: list[dict[str, str]], seed: int, per_class: int) -> list:
    """Deterministic balanced sample. Fail if any class has insufficient rows."""
    if per_class < 1:
        raise ValueError("per_class must be positive")
    grouped: dict[str, list] = {}
    for row in unique_rows(rows).values():
        grouped.setdefault(row["category"], []).append(row)
    result = []
    for label in sorted(grouped):
        group = sorted(
            grouped[label],
            key=lambda r: digest(f"{seed}:{normalize(r['text'])}".encode()),
        )
        if len(group) < per_class:
            raise ValueError("insufficient examples in class")
        result.extend(group[:per_class])
    return result


def heldout_without_overlap(test: list[dict], training: list[dict]) -> tuple[list, int]:
    """For final evaluation only, exclude normalized training/development overlap."""
    known = set(unique_rows(training))
    unique = unique_rows(test)
    filtered = [row for key, row in unique.items() if key not in known]
    return filtered, len(test) - len(filtered)
