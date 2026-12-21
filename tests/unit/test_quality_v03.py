from pathlib import Path

import pytest

from yieldops.evaluation.banking77 import (
    development_split,
    digest,
    heldout_without_overlap,
    normalize,
    read_verified,
    stratified_sample,
    unique_rows,
)
from yieldops.evaluation.experiment_ledger import ExperimentLedger
from yieldops.evaluation.quality_routing import (
    Outcome,
    PairedExample,
    paired_accuracy_interval,
    route,
    select_threshold,
    summarize,
)


def test_split_deterministic_and_disjoint():
    rows = [
        {"text": f"{label} {i}", "category": label}
        for label in ("a", "b")
        for i in range(10)
    ]
    train, dev = development_split(rows, 123)
    assert len(train) == 16 and len(dev) == 4
    assert not set(unique_rows(train)) & set(unique_rows(dev))
    assert development_split(list(reversed(rows)), 123) == (train, dev)
    assert len(stratified_sample(dev, 123, 1)) == 2


def test_conflicts_and_overlap():
    assert normalize(" Ａ  b ") == "a b"
    with pytest.raises(ValueError, match="conflicting"):
        unique_rows([{"text": "A", "category": "x"}, {"text": "a", "category": "y"}])
    kept, excluded = heldout_without_overlap(
        [{"text": "a", "category": "x"}, {"text": "b", "category": "y"}],
        [{"text": "A", "category": "x"}],
    )
    assert excluded == 1 and kept[0]["text"] == "b"


def test_fingerprint_rejects_changed_data(tmp_path: Path):
    (tmp_path / "train.csv").write_text("text,category\na,x\n")
    with pytest.raises(ValueError, match="fingerprint"):
        read_verified(
            "train", tmp_path, {"dataset": {"train_sha256": digest(b"other")}}
        )


def test_invalid_and_failed_count_against_quality():
    m = summarize(["a", "a"], [Outcome("a", 2), Outcome("a", 3, failed=True)], ("a",))
    assert m["accuracy"] == 0.5
    assert m["invalid_prediction_count"] == 1
    assert m["failure_rate"] == 0.5
    assert m["coverage"] == 0.5


def test_routing_counts_fallback_and_never_uses_truth():
    pairs = [
        PairedExample("1", "a", Outcome("b", 10), Outcome("a", 20, 0.01), 0.2),
        PairedExample("2", "b", Outcome("b", 5), Outcome("a", 20, 0.01), 0.9),
    ]
    results, fallback = route(pairs, 0.5, ("a", "b"))
    assert results == [Outcome("a", 30, 0.01), Outcome("b", 5)]
    assert fallback == 0.5
    selected = select_threshold(
        pairs,
        ("a", "b"),
        [0, 0.5, 1],
        min_accuracy=1,
        max_accuracy_loss=0,
        max_failure_rate=0,
        max_p95_ms=100,
    )
    assert selected["selected_threshold"] == 0.5


def test_no_feasible_policy_and_paired_interval():
    pairs = [PairedExample("1", "a", Outcome("b", 1), Outcome("b", 1), 0.5)]
    assert (
        select_threshold(
            pairs,
            ("a", "b"),
            [0, 1],
            min_accuracy=1,
            max_accuracy_loss=0,
            max_failure_rate=0,
            max_p95_ms=100,
        )["selected_threshold"]
        is None
    )
    assert paired_accuracy_interval([True, False], [True, False], seed=1) == (0, 0)
    with pytest.raises(ValueError):
        paired_accuracy_interval([], [], seed=1)


def test_ledger_resumes_without_duplicate_and_freezes_budget(tmp_path: Path):
    path = tmp_path / "ledger.sqlite"
    calls = []
    ledger = ExperimentLedger(path)
    args = ("exp", "item", "model", 0.01, 0.05, 2)
    assert ledger.run_once(*args, lambda: calls.append(1) or {"ok": True}) == {
        "ok": True
    }
    ledger.close()
    ledger = ExperimentLedger(path)
    assert ledger.run_once(*args, lambda: calls.append(2)) == {"ok": True}
    assert calls == [1]
    with pytest.raises(ValueError):
        ledger.reserve("exp", "other", "model", 0.01, 0.1, 2)
    ledger.reserve("exp", "other", "model", 0.01, 0.05, 2)
    with pytest.raises(ValueError, match="manual review"):
        ledger.completed("exp", "other", "model")
    with pytest.raises(ValueError):
        ledger.reserve("exp", "third", "model", 0.01, 0.05, 2)
    ledger.close()


def test_ledger_uncertain_failure_blocks_retry(tmp_path: Path):
    ledger = ExperimentLedger(tmp_path / "ledger.sqlite")

    def fail():
        raise TimeoutError

    args = ("exp", "item", "model", 0.01, 0.05, 2)
    with pytest.raises(TimeoutError):
        ledger.run_once(*args, fail)
    with pytest.raises(ValueError, match="manual review"):
        ledger.run_once(*args, fail)
    ledger.close()


def test_prompt_bounded_and_exact():
    from yieldops.evaluation.quality_prompt import classification_prompt

    assert '"card not working"' in classification_prompt("card not working", ("card",))
    with pytest.raises(ValueError):
        classification_prompt("x" * 4096, ("card",))


def test_unknown_local_label_falls_back():
    pairs = [PairedExample("1", "a", Outcome("unknown", 3), Outcome("a", 4, 0.01), 1)]
    outputs, fraction = route(pairs, 0.5, ("a",))
    assert fraction == 1 and outputs == [Outcome("a", 7, 0.01)]


def test_evaluation_adapter_persists_and_resumes(tmp_path):
    from datetime import datetime, timezone
    from uuid import uuid4

    from yieldops.common.schemas import InferenceResponse, InferenceTelemetry
    from yieldops.evaluation.quality_experiment import evaluate_attempt
    from yieldops.telemetry.store import SQLiteTelemetryStore

    request_id = uuid4()
    telemetry = InferenceTelemetry(
        request_id=request_id,
        experiment_id="exp",
        timestamp_utc=datetime.now(timezone.utc),
        model_name="cloud",
        tenant_id=None,
        task_category="classification",
        input_tokens=10,
        output_tokens=1,
        token_count_provenance="measured",
        end_to_end_latency_ms=15,
        estimated_cost_usd=0.001,
        success=True,
        provenance="measured",
    )
    response = InferenceResponse(
        request_id=request_id, model_name="cloud", output="a", telemetry=telemetry
    )
    ledger = ExperimentLedger(tmp_path / "ledger.sqlite")
    store = SQLiteTelemetryStore(tmp_path / "telemetry.sqlite")
    calls = []
    kwargs = dict(
        experiment_id="exp",
        item_id="1",
        model="cloud",
        labels=("a",),
        ledger=ledger,
        telemetry=store,
        reservation_usd=0.01,
        cap_usd=0.05,
        max_attempts=2,
        infer=lambda: calls.append(1) or response,
    )
    assert evaluate_attempt(**kwargs) == Outcome("a", 15, 0.001)
    assert evaluate_attempt(**kwargs) == Outcome("a", 15, 0.001)
    assert calls == [1] and store.summary().request_count == 1
    ledger.close()
    store.close()


def test_adapter_rejects_simulation(tmp_path):
    from datetime import datetime, timezone
    from uuid import uuid4

    from yieldops.common.schemas import InferenceResponse, InferenceTelemetry
    from yieldops.evaluation.quality_experiment import evaluate_attempt
    from yieldops.telemetry.store import SQLiteTelemetryStore

    request_id = uuid4()
    telemetry = InferenceTelemetry(
        request_id=request_id,
        experiment_id="exp",
        timestamp_utc=datetime.now(timezone.utc),
        model_name="cloud",
        tenant_id=None,
        task_category="classification",
        success=True,
        provenance="simulated",
        token_count_provenance="simulated",
    )
    response = InferenceResponse(
        request_id=request_id, model_name="cloud", output="a", telemetry=telemetry
    )
    ledger = ExperimentLedger(tmp_path / "ledger.sqlite")
    store = SQLiteTelemetryStore(tmp_path / "telemetry.sqlite")
    kwargs = dict(
        experiment_id="exp",
        item_id="1",
        model="cloud",
        labels=("a",),
        ledger=ledger,
        telemetry=store,
        reservation_usd=0.01,
        cap_usd=0.05,
        max_attempts=2,
        infer=lambda: response,
    )
    with pytest.raises(ValueError, match="measured"):
        evaluate_attempt(**kwargs)
    with pytest.raises(ValueError, match="manual review"):
        evaluate_attempt(**kwargs)
    ledger.close()
    store.close()


def test_frozen_comparison_uses_paired_cloud_and_full_cost():
    from yieldops.evaluation.quality_routing import compare_policies

    pairs = [
        PairedExample("1", "a", Outcome("b", 10), Outcome("a", 20, 0.01), 0.1),
        PairedExample("2", "b", Outcome("b", 5), Outcome("a", 20, 0.01), 0.9),
    ]
    report = compare_policies(pairs, ("a", "b"), 0.5, seed=42, replicates=100)
    assert report["fallback_rate"] == 0.5
    assert report["policies"]["adaptive"]["accuracy"] == 1
    assert report["policies"]["adaptive"]["estimated_cloud_cost_usd"] == 0.01
    assert report["policies"]["adaptive"]["p95_latency_ms"] == 30
    assert report["accuracy_difference_vs_cloud_95pct"]["adaptive"] == (0, 1)


def test_replay_rejects_changed_budget(tmp_path):
    ledger = ExperimentLedger(tmp_path / "ledger.sqlite")
    ledger.run_once("exp", "item", "model", 0.01, 0.05, 2, lambda: {"ok": True})
    with pytest.raises(ValueError, match="budget"):
        ledger.run_once("exp", "item", "model", 0.01, 0.1, 2, lambda: {})
    ledger.close()


def test_exact_classification_parser():
    from yieldops.evaluation.quality_prompt import parse_classification

    labels = ("billing", "access")
    assert parse_classification('["billing"]', labels) == "billing"
    assert parse_classification(" billing ", labels) == "billing"
    for bad in (
        '["billing", "access"]',
        '{"label":"billing"}',
        "billing because",
        '["other"]',
    ):
        assert parse_classification(bad, labels) is None


def test_sparse_confusion_preserves_counts():
    from yieldops.evaluation.quality_report import compact_metrics

    full = summarize(["a", "b"], [Outcome("a", 1), Outcome("a", 1)], ("a", "b"))
    compact = compact_metrics(full)
    assert compact["confusion_matrix"] == {"a": {"a": 1}, "b": {"a": 1}}
    assert full["confusion_matrix"]["a"]["b"] == 0
