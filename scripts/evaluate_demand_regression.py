"""Compare a ridge autoregression with time-aware demand baselines."""

import argparse
import csv
import json
from datetime import datetime, timedelta
from pathlib import Path

from scripts.run_milestone_experiments import ROOT
from yieldops.forecasting.baselines import (
    last_value_forecast,
    mean_absolute_error,
    root_mean_squared_error,
    seasonal_naive_forecast,
)
from yieldops.forecasting.regression import ridge_forecast


def evaluate(path: Path, train_rows: int, period: int, penalty: float) -> dict:
    with path.open(newline="") as source:
        rows = list(csv.DictReader(source))
    timestamps = [datetime.fromisoformat(row["timestamp_utc"]) for row in rows]
    if any(b - a != timedelta(hours=1) for a, b in zip(timestamps, timestamps[1:])):
        raise ValueError("data must be consecutive hourly observations")
    if len({row["provenance"] for row in rows}) != 1:
        raise ValueError("data must have one provenance")
    values = [float(row["request_count"]) for row in rows]
    if not 0 < train_rows < len(values) or any(value < 0 for value in values):
        raise ValueError("invalid split or negative demand")
    train, test = values[:train_rows], values[train_rows:]
    forecasts = {
        "last_value": last_value_forecast(train, len(test)),
        "seasonal_naive": seasonal_naive_forecast(
            train, period=period, horizon=len(test)
        ),
        "ridge_autoregression": ridge_forecast(
            train, period=period, horizon=len(test), penalty=penalty
        ),
    }
    return {
        "dataset": path.name,
        "provenance": rows[0]["provenance"],
        "train_rows": len(train),
        "test_rows": len(test),
        "period": period,
        "penalty": penalty,
        "recursive_holdout": True,
        "metrics": {
            name: {
                "mae": mean_absolute_error(test, predictions),
                "rmse": root_mean_squared_error(test, predictions),
            }
            for name, predictions in forecasts.items()
        },
        "limits": "One time split; hyperparameters are fixed in advance. No production validation.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dataset",
        type=Path,
        default=ROOT / "datasets/synthetic/workload_demand_hourly.csv",
    )
    parser.add_argument("--train-rows", type=int, default=504)
    parser.add_argument("--period", type=int, default=24)
    parser.add_argument("--penalty", type=float, default=1)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = (
        json.dumps(
            evaluate(args.dataset, args.train_rows, args.period, args.penalty),
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )
    if args.output:
        with args.output.open("x") as output:
            output.write(result)
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
