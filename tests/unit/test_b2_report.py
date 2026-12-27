"""Verify the private B2 report retains enough data to reproduce its scores."""

from scripts.run_b1_offline import write_json
from yieldops.evaluation import b2_report
from yieldops.evaluation.b1_campaign import bound_manifest, partition_fingerprint
from yieldops.evaluation.b1_classical import row_id
from yieldops.evaluation.b2_classical import frozen_conditions


def test_report_serializes_every_classical_prediction(monkeypatch, tmp_path):
    import json

    training = [{"text": "training question", "category": "intent"}]
    population = [{"text": "evaluation question", "category": "intent"}]
    key = row_id(population[0])
    ledger = tmp_path / "ledger.sqlite"
    conditions = frozen_conditions(training)
    protocol = bound_manifest(
        {
            "version": 1,
            "partitions": {"train": partition_fingerprint(training)},
            "expanded_classical_conditions": conditions,
            "execution": {"ledger": str(ledger)},
            "primary": ["LR-all-df2", "C0"],
            "labels": ["intent"],
        }
    )
    plan = bound_manifest(
        {
            "version": 1,
            "protocol_fingerprint": protocol["fingerprint"],
            "population_fingerprint": partition_fingerprint(population),
        }
    )

    def predict(*_):
        for name, run in conditions.items():
            yield (
                name,
                {
                    "cap": run["level"],
                    "min_df": run["min_df"],
                    "training_count": run["training_count"],
                    "predictions": {key: "intent"},
                },
            )

    monkeypatch.setattr(b2_report, "predictions", predict)
    monkeypatch.setattr(
        b2_report,
        "reconstruct_cloud",
        lambda *_: {
            key: {"status": "valid", "label": "intent"},
        },
    )
    monkeypatch.setattr(
        b2_report,
        "evaluate",
        lambda *_: {
            "evidence": "complete",
            "claude": {"accuracy": 1, "macro_f1": 1},
        },
    )

    path = tmp_path / "report.json"
    write_json(
        path, b2_report.build_report(protocol, plan, ledger, population, training)
    )
    report = json.loads(path.read_bytes())
    assert len(report["learning_curve"]) == 62
    assert report["classical_prediction_records"] == {
        "truth": {key: "intent"},
        "configurations": {name: {key: "intent"} for name in conditions},
    }
