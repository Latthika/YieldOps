"""Deterministic reference metrics for general-purpose inference tasks."""

from __future__ import annotations

import json
import re
import string
from collections import Counter


def _tokens(text: str) -> list[str]:
    return re.findall(r"\w+", text.casefold())


def _overlap_f1(reference: list[str], prediction: list[str]) -> float:
    if not reference or not prediction:
        return float(reference == prediction)
    overlap = sum((Counter(reference) & Counter(prediction)).values())
    return 2 * overlap / (len(reference) + len(prediction))


def question_answer_metrics(reference: str, prediction: str) -> dict[str, float]:
    """Compare normalized answers using exact match and token overlap."""

    def normalize(text: str) -> list[str]:
        text = text.casefold().translate(str.maketrans("", "", string.punctuation))
        return [word for word in text.split() if word not in {"a", "an", "the"}]

    expected, actual = normalize(reference), normalize(prediction)
    return {
        "exact_match": float(expected == actual),
        "token_f1": _overlap_f1(expected, actual),
    }


def summarization_metrics(reference: str, prediction: str) -> dict[str, float]:
    """Compute token overlap and longest-common-subsequence F1."""
    expected, actual = _tokens(reference), _tokens(prediction)
    previous = [0] * (len(actual) + 1)
    for word in expected:
        current = [0]
        for index, other in enumerate(actual, 1):
            current.append(
                previous[index - 1] + 1
                if word == other
                else max(previous[index], current[-1])
            )
        previous = current
    denominator = len(expected) + len(actual)
    return {
        "token_f1": _overlap_f1(expected, actual),
        "lcs_f1": 2 * previous[-1] / denominator if denominator else 1.0,
    }


def extraction_metrics(reference: dict, output: str) -> dict[str, float]:
    """Score exact top-level field values and JSON schema validity."""
    try:
        prediction = json.loads(output)
    except (ValueError, TypeError):
        prediction = None
    valid = isinstance(prediction, dict)
    if not valid:
        prediction = {}
    schema_valid = (
        valid
        and set(prediction) == set(reference)
        and all(
            type(prediction[key]) is type(value) for key, value in reference.items()
        )
    )
    matches = sum(
        key in prediction
        and type(prediction[key]) is type(value)
        and prediction[key] == value
        for key, value in reference.items()
    )
    precision = matches / len(prediction) if prediction else 0.0
    recall = matches / len(reference) if reference else 0.0
    return {
        "json_object_valid": float(valid),
        "reference_shape_valid": float(schema_valid),
        "field_precision": precision,
        "field_recall": recall,
        "field_f1": 2 * precision * recall / (precision + recall)
        if precision + recall
        else 0.0,
        "exact_fields": float(schema_valid and matches == len(reference)),
    }


def fenced_extraction_metrics(reference: dict, output: str) -> dict[str, float]:
    """Measure extraction after removing one complete JSON code fence."""
    match = re.fullmatch(
        r"\s*```(?:json)?\s*\n(.*?)\n```\s*", output, re.DOTALL | re.IGNORECASE
    )
    return extraction_metrics(reference, match.group(1) if match else output)
