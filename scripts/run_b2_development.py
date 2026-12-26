"""Reproduce the expanded curve and lexical groups using the training CSV only."""

import argparse
import json
import os
from collections import defaultdict
from pathlib import Path
from statistics import mean

from scripts.run_b1_offline import prepare_development, write_json
from yieldops.evaluation.b1_classical import LEXICAL, nearest_training
from yieldops.evaluation.b2_classical import predictions
from yieldops.evaluation.banking77 import ROOT
from yieldops.evaluation.classification import classification_metrics


def report(cache, b1):
    train, dev = prepare_development(cache)
    nearest = nearest_training(train, dev)
    truth = {row["id"]: row["label"] for row in nearest}
    labels = sorted(set(truth.values()))
    saved = json.loads((b1 / "development-recovery/attempts.json").read_bytes())
    cloud = {"C0": {}, "C1": {}}
    for row in saved:
        arm, key = row["item"].split(":", 1)
        if row["ledger_status"] == "complete":
            cloud[arm][key] = row["record"]["label"]
    common = [key for key in truth if key in cloud["C0"] and key in cloud["C1"]]
    if len(common) != 153:
        raise ValueError("unexpected B1 common population")

    def score(guesses, keys):
        metrics = classification_metrics(
            [truth[k] for k in keys], [guesses[k] for k in keys], labels=labels
        )
        return {
            k: metrics[k]
            for k in (
                "sample_count",
                "correct_count",
                "accuracy",
                "macro_f1",
                "invalid_prediction_count",
            )
        }

    similarity = {row["id"]: row["score"] for row in nearest}

    def strata(guesses, keys):
        result = {}
        for low, high in ((0, 0.7), (0.7, 0.8), (0.8, 0.9), (0.9, 2)):
            group = [key for key in keys if low <= similarity[key] < high]
            result[f"{low}-{high if high < 2 else 1}"] = (
                score(guesses, group)
                if group
                else {"sample_count": 0, "accuracy": None}
            )
        return result

    models = {}
    grouped = defaultdict(list)
    for name, run in predictions(train, dev):
        guesses = run.pop("predictions")
        metrics = score(guesses, list(truth))
        models[name] = run | {
            "development": metrics,
            "matched_development": score(guesses, common),
            "development_lexical_strata": strata(guesses, list(truth)),
            "matched_lexical_strata": strata(guesses, common),
        }
        grouped[f"{run['cap']}-df{run['min_df']}"].append(metrics)
    summary = {
        name: {
            metric: {"mean": mean(vals), "min": min(vals), "max": max(vals)}
            for metric in ("accuracy", "macro_f1")
            for vals in [[row[metric] for row in rows]]
        }
        for name, rows in grouped.items()
    }
    return {
        "model_count": len(models),
        "development_count": len(truth),
        "common_count": len(common),
        "models": models,
        "summary": summary,
        "lexical_settings": LEXICAL,
        "cumulative": {
            tag: {
                str(th): sum(similarity[k] >= th for k in population)
                for th in (0.7, 0.8, 0.9)
            }
            for tag, population in (("development", truth), ("matched", common))
        },
        "claude": {
            arm: {
                "matched_development": score(guesses, common),
                "matched_lexical_strata": strata(guesses, common),
            }
            for arm, guesses in cloud.items()
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("cache", "b1", "output"):
        parser.add_argument(f"--{key}", required=True, type=Path)
    args = parser.parse_args()
    if args.output.resolve().is_relative_to(ROOT) or args.output.exists():
        raise SystemExit("Use a new private output file outside the worktree")
    os.umask(0o077)
    write_json(args.output, report(args.cache, args.b1))
