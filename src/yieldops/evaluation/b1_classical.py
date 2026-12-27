"""Train-only lexical diagnostics and nested development learning curves."""

from collections import Counter
from statistics import mean
from time import perf_counter

from yieldops.evaluation.banking77 import digest, normalize, stratified_sample
from yieldops.evaluation.classification import classification_metrics

SEEDS = (20261226, 20261227, 20261228, 20261229, 20261230)
LEVELS = (1, 5, 10, 20)
THRESHOLDS = (0.7, 0.8, 0.9)
VECTORIZER = {"ngram_range": (1, 2), "min_df": 2, "max_features": 40000}
CLASSIFIER = {"C": 4, "max_iter": 400, "random_state": 20261115}
LEXICAL = {
    "analyzer": "char",
    "ngram_range": (3, 5),
    "min_df": 1,
    "norm": "l2",
    "lowercase": False,
    "use_idf": True,
    "smooth_idf": True,
}


def row_id(row):
    return digest(normalize(row["text"]).encode())


def indexed(rows):
    result = {row_id(r): r for r in rows}
    if len(result) != len(rows):
        raise ValueError("nonunique normalized row IDs")
    return result


def nested_subsets(train, seed):
    return {level: stratified_sample(train, seed, level) for level in LEVELS}


def nearest_training(train, dev, batch_size=64):
    """Sparse cosine on normalized text; ties favor the smallest training ID."""
    from sklearn.feature_extraction.text import TfidfVectorizer

    if batch_size <= 0 or not train:
        raise ValueError("positive batch size and nonempty train required")
    tid = indexed(train)
    did = indexed(dev)
    keys = sorted(tid)
    vectorizer = TfidfVectorizer(**LEXICAL)
    texts = [normalize(tid[k]["text"]) for k in keys]
    if max(map(len, texts)) < LEXICAL["ngram_range"][0]:
        raise ValueError("training text yields no character n-grams")
    matrix = vectorizer.fit_transform(texts)
    result = []
    records = list(did.items())
    for start in range(0, len(records), batch_size):
        batch = records[start : start + batch_size]
        queries = vectorizer.transform([normalize(r["text"]) for _, r in batch])
        scores = (queries @ matrix.T).tocsr()
        for i, (key, row) in enumerate(batch):
            values = scores.getrow(i)
            best = min(
                zip(values.indices, values.data, strict=True),
                key=lambda pair: (-pair[1], pair[0]),
                default=(0, 0.0),
            )
            exact = key in tid
            nearest = key if exact and best[1] == 0 else keys[best[0]]
            result.append(
                {
                    "id": key,
                    "nearest_id": nearest,
                    "score": min(1.0, float(best[1])),
                    "label": row["category"],
                    "nearest_label": tid[nearest]["category"],
                    "exact": exact,
                    "zero_vector": queries[i].nnz == 0,
                }
            )
    return result


def lexical_summary(matches):
    def describe(rows):
        by_threshold = {}
        for t in THRESHOLDS:
            group = [r for r in rows if r["score"] >= t]
            same = sum(r["label"] == r["nearest_label"] for r in group)
            by_threshold[str(t)] = {
                "count": len(group),
                "proportion": len(group) / len(rows),
                "matching": same,
                "conflicting": len(group) - same,
            }
        s = sorted(r["score"] for r in rows)
        return {
            "support": len(rows),
            "min": s[0],
            "max": s[-1],
            "mean": mean(s),
            "p50": (s[(len(s) - 1) // 2] + s[len(s) // 2]) / 2,
            "thresholds": by_threshold,
        }

    return {
        "overall": describe(matches),
        "exact": sum(r["exact"] for r in matches),
        "zero_vectors": sum(r["zero_vector"] for r in matches),
        "classes": {
            label: describe([r for r in matches if r["label"] == label])
            for label in sorted({r["label"] for r in matches})
        },
    }


def fit_classical(training):
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline

    model = make_pipeline(
        TfidfVectorizer(**VECTORIZER), LogisticRegression(**CLASSIFIER)
    )
    return model.fit([r["text"] for r in training], [r["category"] for r in training])


def subgroup_accuracy(records, similarity):
    if set(records) - set(similarity):
        raise ValueError("unverified prediction IDs")
    groups = {"<0.7": [], "[0.7,0.8)": [], "[0.8,0.9)": [], ">=0.9": []}
    for id_, (label, prediction) in records.items():
        evidence = similarity[id_]
        if evidence["label"] != label:
            raise ValueError("prediction truth does not align by ID")
        t = evidence["score"]
        group = (
            "<0.7"
            if t < 0.7
            else "[0.7,0.8)"
            if t < 0.8
            else "[0.8,0.9)"
            if t < 0.9
            else ">=0.9"
        )
        groups[group].append(label == prediction)
    return {
        k: {
            "count": len(v),
            "correct": sum(v),
            "accuracy": sum(v) / len(v) if v else None,
        }
        for k, v in groups.items()
    }


def run_classical(train, dev, matches, matched_samples):
    labels = tuple(sorted({r["category"] for r in train}))
    ids = [row_id(row) for row in dev]
    truth = [r["category"] for r in dev]
    sim = {r["id"]: r for r in matches}
    if set(sim) != set(ids) or len(set(ids)) != len(ids):
        raise ValueError("similarity must cover unique development IDs")
    conditions = [
        (str(level), seed, subset)
        for seed in SEEDS
        for level, subset in nested_subsets(train, seed).items()
    ]
    conditions.append(("all", None, train))
    for level, seed, training in conditions:
        selected = [row_id(r) for r in training]
        if set(selected) & set(ids) or set(
            Counter(r["category"] for r in training)
        ) != set(labels):
            raise ValueError("bad training population")
        start = perf_counter()
        model = fit_classical(training)
        training_seconds = perf_counter() - start
        start = perf_counter()
        guesses = model.predict([r["text"] for r in dev]).tolist()
        prediction_seconds = perf_counter() - start
        metrics = classification_metrics(truth, guesses, labels=labels)
        metrics.pop("confusion_matrix")
        rows = dict(zip(ids, zip(truth, guesses, strict=True), strict=True))
        eligible_metrics = {}
        for name, sample_ids in matched_samples.items():
            outcomes = [rows[k] for k in sample_ids]
            actual, predicted = zip(*outcomes, strict=True)
            subset = classification_metrics(actual, predicted, labels=labels)
            eligible_metrics[name] = {
                k: subset[k] for k in ("accuracy", "macro_f1", "sample_count")
            }
        yield {
            "level": level,
            "seed": seed,
            "training_count": len(training),
            "training_ids": selected,
            "training_fingerprint": digest("\n".join(selected).encode()),
            "train_seconds": training_seconds,
            "predict_seconds": prediction_seconds,
            "metrics": metrics,
            "support": dict(Counter(truth)),
            "subgroups": subgroup_accuracy(rows, sim),
            "matched_sample_metrics": eligible_metrics,
            "predictions": rows,
        }
