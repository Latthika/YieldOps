"""Descriptive paired accuracy inference for fixed, matched predictions."""

import random
from math import comb


def paired_accuracy(
    truth: list[str],
    first: list[str | None],
    second: list[str | None],
    *,
    seed: int,
    replicates: int = 2000,
) -> dict:
    """Paired percentile bootstrap and two-sided exact McNemar binomial test."""
    n = len(truth)
    if not n or len(first) != n or len(second) != n or replicates < 2:
        raise ValueError(
            "aligned nonempty predictions and at least two replicates required"
        )
    a = [p == t for p, t in zip(first, truth, strict=True)]
    b = [p == t for p, t in zip(second, truth, strict=True)]
    first_only = sum(x and not y for x, y in zip(a, b, strict=True))
    second_only = sum(y and not x for x, y in zip(a, b, strict=True))
    discordant = first_only + second_only
    p = min(
        1.0,
        2
        * sum(comb(discordant, k) for k in range(min(first_only, second_only) + 1))
        / 2**discordant,
    )
    differences = [int(x) - int(y) for x, y in zip(a, b, strict=True)]
    rng = random.Random(seed)
    draws = sorted(
        sum(differences[rng.randrange(n)] for _ in range(n)) / n
        for _ in range(replicates)
    )
    return {
        "n": n,
        "first_correct": sum(a),
        "second_correct": sum(b),
        "both_correct": sum(x and y for x, y in zip(a, b, strict=True)),
        "both_wrong": sum(not x and not y for x, y in zip(a, b, strict=True)),
        "first_only_correct": first_only,
        "second_only_correct": second_only,
        "accuracy_difference": (first_only - second_only) / n,
        "paired_accuracy_percentile_95": [
            draws[int(0.025 * (replicates - 1))],
            draws[int(0.975 * (replicates - 1))],
        ],
        "exact_mcnemar_two_sided_p": p,
        "bootstrap_replicates": replicates,
        "seed": seed,
    }
