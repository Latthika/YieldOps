"""Create reproducible, balanced schedules for bounded benchmark trials."""

import random


def paired_trial_order(
    variants: list[str], repetitions: int, seed: int
) -> list[tuple[str, int]]:
    """Shuffle each round and reverse the preceding order in paired rounds."""
    if (
        len(variants) < 2
        or len(set(variants)) != len(variants)
        or any(not variant for variant in variants)
        or not 1 <= repetitions <= 10
    ):
        raise ValueError("need unique variants and 1–10 repetitions")
    rng = random.Random(seed)
    schedule = []
    order = []
    for repetition in range(repetitions):
        if repetition % 2 == 0:
            order = list(variants)
            rng.shuffle(order)
        else:
            order = list(reversed(order))
        schedule.extend((variant, repetition + 1) for variant in order)
    return schedule
