"""Run B1 on pinned training CSV only. Results require a new private directory."""

import argparse
import csv
import json
import os
import platform
from pathlib import Path

from yieldops.evaluation.b1_classical import (
    indexed,
    lexical_summary,
    nearest_training,
    row_id,
    run_classical,
    subgroup_accuracy,
)
from yieldops.evaluation.banking77 import (
    development_split,
    protocol,
    read_verified,
    stratified_sample,
)


def write_json(path, data):
    with path.open("x", encoding="utf-8") as out:
        json.dump(data, out, indent=2, allow_nan=False)
        out.write("\n")


def prepare_development(cache):
    config = protocol()
    return development_split(read_verified("train", cache, config), config["seed"])


def main():
    import sklearn

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    folder = args.output.resolve()
    if folder.is_relative_to(root):
        raise SystemExit("Choose a private output directory outside the worktree")
    os.umask(0o077)
    folder.mkdir(mode=0o700)
    train, dev = prepare_development(args.cache)
    assert len(train) == 8030 and len(dev) == 1969
    a, b = indexed(train), indexed(dev)
    matches = nearest_training(train, dev)
    by_id = {m["id"]: m for m in matches}
    old = json.loads(
        (root / "experiments/quality_v03/results/dev_classical.json").read_bytes()
    )
    predictions = {
        r["id"]: (r["truth"], r["prediction"]) for r in old["E1_paired_development"]
    }
    expected = {row_id(row) for row in stratified_sample(dev, protocol()["seed"], 1)}
    if set(predictions) != expected or len(predictions) != len(
        old["E1_paired_development"]
    ):
        raise ValueError("saved records do not match historical IDs")
    summary = lexical_summary(matches)
    summary["historical_accuracy_77_only"] = subgroup_accuracy(predictions, by_id)
    write_json(folder / "near-duplicate-summary.json", summary)
    write_json(folder / "nearest-training.json", matches)
    sample = []
    for same in (True, False):
        group = sorted(
            (m for m in matches if (m["label"] == m["nearest_label"]) == same),
            key=lambda m: (-m["score"], m["id"]),
        )
        sample.extend(group[:5])
        sample.extend(
            next((m,) for m in group if 0.7 <= m["score"] < 0.8)
            if any(0.7 <= m["score"] < 0.8 for m in group)
            else ()
        )
    with (folder / "private-review.csv").open("x", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(
            out, fieldnames=[*sample[0], "development_text", "training_text"]
        )
        writer.writeheader()
        for item in sample:
            writer.writerow(
                item
                | {
                    "development_text": b[item["id"]]["text"],
                    "training_text": a[item["nearest_id"]]["text"],
                }
            )
    matched = {
        str(n): [row_id(r) for r in stratified_sample(dev, 20261226, n)] for n in (2, 3)
    }
    rows = []
    for result in run_classical(train, dev, matches, matched):
        prefix = f"level-{result['level']}-seed-{result['seed']}"
        write_json(folder / (prefix + ".json"), result)
        rows.append(
            {
                k: v
                for k, v in result.items()
                if k not in ("training_ids", "predictions")
            }
        )
        print(prefix, round(result["metrics"]["accuracy"], 4), flush=True)
    write_json(
        folder / "learning-curve.json",
        {
            "python": platform.python_version(),
            "sklearn": sklearn.__version__,
            "runs": rows,
        },
    )


if __name__ == "__main__":
    main()
