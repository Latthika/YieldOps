"""Prespecified B2 paired point estimates, uncertainty and decision rules."""

from collections import Counter

import numpy as np
from scipy.stats import binomtest

SEED = 20261231
REPLICATES = 10_000
OUTCOMES = ("valid", "invalid", "failed", "uncertain", "missing")
UNRESOLVED = ("uncertain", "missing")


def decision(lower, upper):
    if lower > 0:
        return "BETTER"
    if lower > -0.02:
        return "GOOD ENOUGH"
    if upper < -0.02:
        return "NOT GOOD ENOUGH"
    return "NO CLEAR ANSWER"


def stratified_indices(truth, classes, replicates=REPLICATES):
    rng = np.random.Generator(np.random.PCG64(SEED))
    groups = [np.flatnonzero(truth == i) for i in range(classes)]
    if any(not len(group) for group in groups):
        raise ValueError("every fixed label must have support")
    return np.concatenate(
        [rng.choice(group, size=(replicates, len(group))) for group in groups], axis=1
    )


def _scores(truth, pred, support):
    correct = truth == pred
    tp = np.bincount(truth[correct], minlength=len(support))
    count = np.bincount(pred[pred >= 0], minlength=len(support))
    return float(correct.mean()), float(np.mean(2 * tp / (support + count)))


def intervals(truth, classical, claude, classes, replicates=REPLICATES):
    draws = stratified_indices(truth, classes, replicates)
    support = np.bincount(truth, minlength=classes)
    differences = np.empty((replicates, 2))
    for j, indices in enumerate(draws):
        a, b = [
            _scores(truth[indices], model[indices], support)
            for model in (classical, claude)
        ]
        differences[j] = (
            (
                int((truth[indices] == classical[indices]).sum())
                - int((truth[indices] == claude[indices]).sum())
            )
            / len(truth),
            a[1] - b[1],
        )
    return differences, np.percentile(differences, [2.5, 97.5], axis=0).T


def mcnemar(classical_only, claude_only):
    n = classical_only + claude_only
    return float(binomtest(classical_only, n).pvalue) if n else 1.0


def evaluate(truth, classical, claude, labels, *, expected_count=None):
    if expected_count is None:
        expected_count = 2995
        if len(labels) != 77:
            raise ValueError("B2 requires exactly 77 fixed labels")
    if len(truth) != expected_count or not truth or len(set(labels)) != len(labels):
        raise ValueError("invalid planned population or labels")
    label_ids = {label: i for i, label in enumerate(labels)}
    if set(truth.values()) != set(label_ids):
        raise ValueError("every fixed label must have support")
    keys = list(truth)
    y = np.array([label_ids[truth[key]] for key in keys])
    counts = np.bincount(y, minlength=len(labels))

    def encode(records):
        if set(records) - set(truth):
            raise ValueError("unexpected prediction ID")
        statuses, guesses = [], []
        for key in keys:
            row = records.get(key, {"status": "missing", "label": None})
            status, label = row["status"], row.get("label")
            if status not in OUTCOMES or (status == "valid" and label not in label_ids):
                raise ValueError("invalid outcome record")
            statuses.append(status)
            guesses.append(label_ids[label] if status == "valid" else -1)
        return np.array(guesses), np.array(statuses)

    a, a_state = encode(classical)
    b, b_state = encode(claude)
    _, bounds = intervals(y, a, b, len(labels))
    ac, bc = a == y, b == y
    left, right = int((ac & ~bc).sum()), int((~ac & bc).sum())
    ap, bp = _scores(y, a, counts), _scores(y, b, counts)
    pending_a, pending_b = np.isin(a_state, UNRESOLVED), np.isin(b_state, UNRESOLVED)
    complete = np.isin(a_state, ("valid", "invalid")) & np.isin(
        b_state, ("valid", "invalid")
    )
    upper = float((ac | bc).mean())

    def point(correct_a, correct_b):
        return 100 * (int(correct_a.sum()) - int(correct_b.sum())) / len(y)

    def summary(scores, state):
        n = Counter(state)
        return {
            "accuracy": scores[0],
            "macro_f1": scores[1],
            "outcomes": {outcome: n[outcome] for outcome in OUTCOMES},
        }

    return {
        "denominator": len(y),
        "singleton_labels": [
            label for label, n in zip(labels, counts, strict=True) if n == 1
        ],
        "classical": summary(ap, a_state),
        "claude": summary(bp, b_state),
        "accuracy_difference_pp": point(ac, bc),
        "accuracy_interval_pp": list(100 * bounds[0]),
        "macro_f1_difference_pp": 100 * (ap[1] - bp[1]),
        "macro_f1_interval_pp": list(100 * bounds[1]),
        "decision": decision(*bounds[0]),
        "evidence": "complete" if complete.all() else "incomplete_operational",
        "mcnemar_p": mcnemar(left, right),
        "paired_counts": {
            "both_correct": int((ac & bc).sum()),
            "classical_only": left,
            "claude_only": right,
            "both_incorrect": int((~ac & ~bc).sum()),
        },
        "complete_pairs": {
            "count": int(complete.sum()),
            "classical_correct": int((ac & complete).sum()),
            "claude_correct": int((bc & complete).sum()),
        },
        "hypothetical_accuracy_difference_pp": {
            "all_unresolved_correct": point(ac | pending_a, bc | pending_b),
            "classical_worst": point(ac, bc | pending_b),
            "classical_best": point(ac | pending_a, bc),
        },
        "perfect_router": {
            "accuracy": upper,
            "gain_over_classical_pp": 100 * right / len(y),
            "gain_over_claude_pp": 100 * left / len(y),
            "unresolved_optimistic_accuracy": float(
                (ac | bc | pending_a | pending_b).mean()
            ),
            "conditional_on_observed_outcomes": not bool(complete.all()),
        },
    }
