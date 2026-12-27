"""Train-only expanded classical sensitivity analysis for B2."""

from collections import defaultdict
from time import perf_counter

from yieldops.evaluation.b1_classical import (
    CLASSIFIER,
    SEEDS,
    VECTORIZER,
    indexed,
    row_id,
)
from yieldops.evaluation.banking77 import digest, normalize

CAPS = (1, 5, 10, 20, 40, 70)


def conditions(training):
    groups = defaultdict(list)
    indexed(training)
    for row in training:
        groups[row["category"]].append(row)
    result = {}
    for seed in SEEDS:
        ordered = [
            sorted(
                groups[label],
                key=lambda r: digest(f"{seed}:{normalize(r['text'])}".encode()),
            )
            for label in sorted(groups)
        ]
        for cap in CAPS:
            rows = [row for group in ordered for row in group[:cap]]
            for min_df in (1, 2):
                result[f"LR{cap}-{seed}-df{min_df}"] = (cap, seed, min_df, rows)
    for min_df in (1, 2):
        result[f"LR-all-df{min_df}"] = ("all", None, min_df, training)
    return result


def frozen_conditions(training):
    return {
        name: {
            "level": cap,
            "seed": seed,
            "min_df": min_df,
            "training_ids": [row_id(row) for row in rows],
            "training_count": len(rows),
        }
        for name, (cap, seed, min_df, rows) in conditions(training).items()
    }


def predictions(training, queries):
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline

    query_ids = indexed(queries)
    if set(indexed(training)) & set(query_ids):
        raise ValueError("classical evaluation population overlaps fitting")
    texts = [row["text"] for row in queries]
    for name, (cap, seed, min_df, rows) in conditions(training).items():
        model = make_pipeline(
            TfidfVectorizer(**(VECTORIZER | {"min_df": min_df})),
            LogisticRegression(**CLASSIFIER),
        )
        start = perf_counter()
        model.fit([r["text"] for r in rows], [r["category"] for r in rows])
        fitted = perf_counter()
        labels = model.predict(texts).tolist()
        end = perf_counter()
        yield (
            name,
            {
                "cap": cap,
                "seed": seed,
                "min_df": min_df,
                "training_count": len(rows),
                "fit_seconds": fitted - start,
                "batch_predict_seconds": end - fitted,
                "predictions": dict(zip(query_ids, labels, strict=True)),
            },
        )
