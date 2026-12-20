"""Small, dependency-free metrics for fixed-label classification evaluation."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable

LABELS = ("account_access", "billing", "general", "technical_support")
_LABEL_PATTERN = re.compile(
    r"(?<![a-z0-9_])(?:account_access|billing|general|technical_support)(?![a-z0-9_])",
    re.IGNORECASE,
)


def parse_label(output: str, labels: Iterable[str] = LABELS) -> str | None:
    """Accept exactly one known label in the response; ambiguous output is invalid."""
    allowed = set(labels)
    matches = {match.group(0).lower() for match in _LABEL_PATTERN.finditer(output)}
    matches &= allowed
    return next(iter(matches)) if len(matches) == 1 else None


def classification_metrics(
    expected: Iterable[str],
    predicted: Iterable[str | None],
    *,
    labels: Iterable[str] = LABELS,
) -> dict[str, object]:
    """Calculate accuracy, macro-F1 and confusion counts, including invalid outputs."""
    label_list = tuple(labels)
    actual = list(expected)
    guesses = list(predicted)
    if not label_list or len(set(label_list)) != len(label_list):
        raise ValueError("labels must be non-empty and unique")
    if len(actual) != len(guesses):
        raise ValueError("expected and predicted must have equal lengths")
    if not actual:
        raise ValueError("at least one prediction is required")
    if any(value not in label_list for value in actual):
        raise ValueError("expected labels must be in labels")

    columns = (*label_list, "invalid")
    matrix = {label: {column: 0 for column in columns} for label in label_list}
    correct_by_label = Counter()
    support_by_label = Counter(actual)
    predicted_counts = Counter()
    correct = 0
    f1_values: list[float] = []
    for truth, guess in zip(actual, guesses, strict=True):
        column = guess if guess in label_list else "invalid"
        matrix[truth][column] += 1
        if guess in label_list:
            predicted_counts[guess] += 1
        if truth == guess:
            correct += 1
            correct_by_label[truth] += 1

    for label in label_list:
        tp = correct_by_label[label]
        fp = predicted_counts[label] - tp
        fn = support_by_label[label] - tp
        denominator = 2 * tp + fp + fn
        f1_values.append((2 * tp / denominator) if denominator else 0.0)

    return {
        "sample_count": len(actual),
        "correct_count": correct,
        "invalid_prediction_count": sum(value not in label_list for value in guesses),
        "accuracy": correct / len(actual),
        "macro_f1": sum(f1_values) / len(f1_values),
        "labels": list(label_list),
        "confusion_matrix": matrix,
        "per_class_accuracy": {
            label: correct_by_label[label] / support_by_label[label]
            for label in label_list
            if support_by_label[label]
        },
    }
