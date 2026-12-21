"""Post-evaluation reporting amendment. Original study artifacts remain unchanged."""

from itertools import combinations

from yieldops.evaluation.paired_accuracy import paired_accuracy


def corrected_uncertainty(
    truth: list[str],
    predictions: dict[str, list[str | None]],
    *,
    seed: int,
    replicates: int = 2000,
) -> dict:
    """Report accuracy uncertainty only; fixed-label macro-F1 bootstrap is invalid here."""
    return {
        "method": "paired ordinary example bootstrap for accuracy; exact two-sided McNemar",
        "macro_f1_intervals": None,
        "macro_f1_interval_status": "invalidated: resampling omits classes and fixed-label zero division depresses macro-F1",
        "limitations": "Exploratory exchangeable-example assumptions; one example per class cannot estimate within-class variation. No population-wide inference.",
        "pairs": {
            f"{a} minus {b}": paired_accuracy(
                truth, predictions[a], predictions[b], seed=seed, replicates=replicates
            )
            for a, b in combinations(predictions, 2)
        },
    }
