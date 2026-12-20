import json
from pathlib import Path

from yieldops.optimizer.concurrency import SweepConstraints, analyze_concurrency_sweep

ROOT = Path(__file__).resolve().parents[2]


def test_saved_measured_sweep_withholds_quality_mismatched_recommendation():
    benchmark = json.loads(
        (ROOT / "experiments/results/milestone_4_concurrency.json").read_text()
    )
    quality = json.loads(
        (ROOT / "experiments/results/model_quality_synthetic.json").read_text()
    )
    result = analyze_concurrency_sweep(
        benchmark,
        quality,
        SweepConstraints(
            max_client_p95_ms=600,
            min_quality_accuracy=0.15,
            max_error_rate=0.02,
            allow_synthetic_quality=True,
        ),
    )
    assert result["measured_performance_pareto_front"] == [
        "concurrency-1",
        "concurrency-4",
    ]
    assert result["selected_candidate"] is None
    assert result["recommendation_status"] == "withheld_no_feasible_candidate"
    assert all(
        not candidate["quality_config_match"] for candidate in result["candidates"]
    )
