"""A small ridge autoregression for reproducible demand experiments."""

from __future__ import annotations

from collections.abc import Sequence


def ridge_forecast(
    history: Sequence[float], *, period: int, horizon: int, penalty: float = 1.0
) -> list[float]:
    """Fit lag-1 and seasonal-lag features on history, then forecast recursively."""
    if period < 2 or len(history) < period + 2 or horizon < 1 or penalty <= 0:
        raise ValueError(
            "need sufficient history, period >= 2 and positive horizon and penalty"
        )
    # Solve the three-variable regularized normal equations with pivoting.
    rows = [
        (1.0, history[i - 1], history[i - period]) for i in range(period, len(history))
    ]
    targets = history[period:]
    matrix = [
        [
            sum(row[i] * row[j] for row in rows) + (penalty if i == j and i else 0)
            for j in range(3)
        ]
        + [sum(row[i] * target for row, target in zip(rows, targets))]
        for i in range(3)
    ]
    for column in range(3):
        pivot = max(range(column, 3), key=lambda i: abs(matrix[i][column]))
        matrix[column], matrix[pivot] = matrix[pivot], matrix[column]
        divisor = matrix[column][column]
        if abs(divisor) < 1e-12:
            raise ValueError("singular regression matrix")
        matrix[column] = [value / divisor for value in matrix[column]]
        for i in range(3):
            if i != column:
                factor = matrix[i][column]
                matrix[i] = [a - factor * b for a, b in zip(matrix[i], matrix[column])]
    weights = [row[-1] for row in matrix]
    values = list(history)
    predictions = []
    for _ in range(horizon):
        prediction = max(
            0.0, weights[0] + weights[1] * values[-1] + weights[2] * values[-period]
        )
        predictions.append(prediction)
        values.append(prediction)
    return predictions
