import json
from pathlib import Path

import pytest

from yieldops.agents.matched_evidence import candidate_from_matched_payload
from yieldops.agents.schemas import OptimizationConstraints, OptimizationObjective
from yieldops.agents.tools import evaluate_candidates_tool

ROOT = Path(__file__).resolve().parents[2]


def test_saved_matched_evidence_is_rejected_by_quality_gate():
    payload = json.loads(
        (ROOT / "experiments/results/matched_quality_c4.json").read_text()
    )
    candidate = candidate_from_matched_payload(payload, candidate_id="fixture")
    result = evaluate_candidates_tool(
        [candidate],
        OptimizationConstraints(
            min_quality_accuracy=0.8,
            max_p95_latency_ms=300,
            max_error_rate=0.02,
            allow_synthetic_quality_evidence=True,
        ),
        OptimizationObjective.MAXIMIZE_THROUGHPUT,
    )
    assert result["selected_candidate"] is None
    assert candidate.quality_accuracy == pytest.approx(5 / 24)


def test_unverified_report_cannot_be_converted():
    with pytest.raises(ValueError, match="provenance"):
        candidate_from_matched_payload({}, candidate_id="fixture")
