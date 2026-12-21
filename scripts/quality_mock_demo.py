"""Exercise routing and reporting with explicitly synthetic model outcomes."""

import json

from yieldops.evaluation.quality_routing import (
    Outcome,
    PairedExample,
    compare_policies,
    select_threshold,
)


def main() -> None:
    examples = [
        PairedExample(
            "a", "billing", Outcome("billing", 10), Outcome("billing", 500, 0.001), 0.95
        ),
        PairedExample(
            "b", "access", Outcome("billing", 12), Outcome("access", 600, 0.001), 0.25
        ),
        PairedExample(
            "c",
            "access",
            Outcome(None, 11, failed=True),
            Outcome("access", 550, 0.001),
            0,
        ),
    ]
    labels = ("billing", "access")
    selection = select_threshold(
        examples,
        labels,
        [0, 0.5, 1],
        min_accuracy=1,
        max_accuracy_loss=0,
        max_failure_rate=0,
        max_p95_ms=3000,
    )
    report = compare_policies(
        examples, labels, selection["selected_threshold"], seed=42, replicates=100
    )
    print(
        json.dumps(
            {
                "provenance": "synthetic_fixture_only",
                "selected_threshold": selection["selected_threshold"],
                "fallback_rate": report["fallback_rate"],
                "adaptive_accuracy": report["policies"]["adaptive"]["accuracy"],
                "cloud_cost_usd": report["policies"]["always_cloud"][
                    "estimated_cloud_cost_usd"
                ],
                "adaptive_cloud_cost_usd": report["policies"]["adaptive"][
                    "estimated_cloud_cost_usd"
                ],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
