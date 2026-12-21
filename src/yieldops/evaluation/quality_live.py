"""Guarded live-study preparation and offline policy analysis."""

from dataclasses import asdict
from pathlib import Path

from yieldops.evaluation.banking77 import (
    development_split,
    digest,
    heldout_without_overlap,
    normalize,
    read_verified,
    stratified_sample,
)
from yieldops.evaluation.quality_prompt import classification_prompt
from yieldops.evaluation.quality_routing import Outcome, PairedExample

MODEL = "claude-haiku-4-5-20251001"
EXPERIMENT = "yieldops-v03-banking77-live-v1"
CAP = 0.82
MAX_REQUESTS = 154
RESERVATION = 0.00528


def prepare(config: dict, cache: Path) -> tuple[dict, dict, tuple[str, ...], dict]:
    """Verify splits and build balanced samples without exposing held-out content."""
    raw = read_verified("train", cache, config)
    train, dev = development_split(raw, config["seed"])
    test_raw = read_verified("test", cache, config)
    test, excluded = heldout_without_overlap(test_raw, raw)
    labels = tuple(sorted({r["category"] for r in train}))
    if len(labels) != config["dataset"]["labels"]:
        raise ValueError("unexpected training labels")
    samples = {}
    for name, rows in (("development", dev), ("heldout", test)):
        if {r["category"] for r in rows} != set(labels):
            raise ValueError("split label coverage mismatch")
        sample = stratified_sample(rows, config["seed"], 1)
        if len(sample) != len(labels):
            raise ValueError("sample size mismatch")
        for row in sample:
            classification_prompt(row["text"], labels)
        samples[name] = sample
    audit = {
        "training_count": len(train),
        "development_count": len(dev),
        "official_test_count": len(test_raw),
        "overlap_or_duplicate_excluded": excluded,
        "eligible_test_count": len(test),
        "classes": len(labels),
        "cloud_allocation": {"development": 77, "heldout": 77},
        "heldout_usage": "hash, overlap and sample feasibility checks only",
        "sample_fingerprints": {
            name: digest(
                "\n".join(digest(normalize(r["text"]).encode()) for r in rows).encode()
            )
            for name, rows in samples.items()
        },
    }
    return samples, {"train": train, "development": dev, "heldout": test}, labels, audit


def encode_outcome(outcome: Outcome) -> dict:
    return asdict(outcome)


def paired(rows: list[dict], classical: dict, cloud: dict) -> list[PairedExample]:
    result = []
    for row in rows:
        key = digest(normalize(row["text"]).encode())
        a, b = classical[key], cloud[key]
        result.append(
            PairedExample(
                key,
                row["category"],
                Outcome(**a["outcome"]),
                Outcome(**b),
                a["confidence"],
            )
        )
    return result
