"""Compact report serialization. Missing confusion cells have count zero."""


def compact_metrics(metrics: dict) -> dict:
    """Retain all nonzero confusion counts and the complete label ordering."""
    result = dict(metrics)
    result["confusion_matrix"] = {
        label: {prediction: count for prediction, count in row.items() if count}
        for label, row in metrics["confusion_matrix"].items()
    }
    result["confusion_matrix_format"] = "sparse; omitted cells are zero"
    return result
