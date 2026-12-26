"""Prespecified fabricated paired-accuracy coverage experiment."""

import json
from math import sqrt

import numpy as np

from yieldops.evaluation.b2_statistics import stratified_indices


def simulate():
    rng = np.random.default_rng(20270101)
    truth = np.repeat(np.arange(3), [25, 50, 75])
    indices = stratified_indices(truth, 3)
    repetitions = 400
    covered = 0
    for _ in range(repetitions):
        paired_delta = rng.choice([0, 1, -1, 0], len(truth), p=[0.58, 0.14, 0.09, 0.19])
        lower, upper = np.percentile(paired_delta[indices].mean(axis=1), [2.5, 97.5])
        covered += lower <= 0.05 <= upper
    coverage = int(covered) / repetitions
    return {
        "covered": int(covered),
        "datasets": repetitions,
        "coverage": coverage,
        "monte_carlo_se": sqrt(coverage * (1 - coverage) / repetitions),
        "in_prespecified_tolerance": 0.92 <= coverage <= 0.98,
    }


if __name__ == "__main__":
    print(json.dumps(simulate(), indent=2))
