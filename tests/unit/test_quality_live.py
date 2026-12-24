import pytest

from yieldops.evaluation.quality_statistics import calibration, quality_intervals


def test_calibration_bins_and_risk():
    result = calibration(["a", "b"], ["a", "a"], [0.9, 0.1])
    assert result["ece"] == pytest.approx(0.1)
    assert result["risk_coverage"][0]["risk"] == 0.5
    assert result["risk_coverage"][-1]["risk"] is None
    with pytest.raises(ValueError):
        calibration(["a"], ["a"], [1.1])


def test_paired_bootstrap_identical_policies():
    result = quality_intervals(
        ["a", "b"],
        {"a": ["a", None], "b": ["a", None]},
        ("a", "b"),
        seed=1,
        replicates=100,
    )
    assert result["differences"]["a minus b"]["accuracy"] == [0, 0]
    with pytest.raises(ValueError):
        quality_intervals(["a"], {"a": []}, ("a",), seed=1)


def test_legacy_bootstrap_reports_accuracy_only_for_singleton_classes():
    truth = ["a", "b"]
    result = quality_intervals(
        truth,
        {"first": truth, "second": truth},
        ("a", "b"),
        seed=1,
        replicates=100,
    )
    assert result["policies"] == {
        "first": {"accuracy": [1, 1]},
        "second": {"accuracy": [1, 1]},
    }
    assert result["differences"] == {"first minus second": {"accuracy": [0, 0]}}
    assert "disabled" in result["macro_f1_interval_status"]


def test_live_pairing_rejects_missing_outcome():
    from yieldops.evaluation.quality_live import paired

    with pytest.raises(KeyError):
        paired([{"text": "a", "category": "a"}], {}, {})


def test_development_evidence_refuses_existing_result_before_analysis(
    tmp_path, monkeypatch
):
    from scripts import quality_development_evidence

    result = tmp_path / "dev_matched_evidence.json"
    original = b'{ "historical": true }\n'
    result.write_bytes(original)
    monkeypatch.setattr(quality_development_evidence, "RESULTS", tmp_path)
    monkeypatch.setattr(
        quality_development_evidence,
        "protocol",
        lambda: pytest.fail("analysis started before the overwrite check"),
    )

    with pytest.raises(SystemExit, match="Refusing to overwrite"):
        quality_development_evidence.main()
    assert result.read_bytes() == original


def test_preflight_requires_complete_class_coverage(tmp_path, monkeypatch):
    from yieldops.evaluation import quality_live

    monkeypatch.setattr(
        quality_live,
        "read_verified",
        lambda split, *_: [
            {"text": "a", "category": "a"},
            {"text": "b", "category": "b"},
        ],
    )
    with pytest.raises(ValueError, match="training labels"):
        quality_live.prepare({"seed": 1, "dataset": {"labels": 77}}, tmp_path)


def test_live_missing_key_never_constructs_backend(monkeypatch):
    from scripts import quality_live

    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(
        "sys.argv", ["quality_live", "development", "--approve-paid-study"]
    )
    monkeypatch.setattr(quality_live, "prepare", lambda *_: ({}, {}, (), {}))
    monkeypatch.setattr(
        quality_live, "AnthropicBackend", lambda *_: pytest.fail("provider constructed")
    )
    with pytest.raises(SystemExit, match="No API request"):
        quality_live.main()


def test_replay_withholds_failed_quality_gate():
    from scripts.quality_live_analysis import analyze
    from yieldops.evaluation.banking77 import digest

    key = digest(b"example")
    samples = {"development": [{"text": "example", "category": "a"}]}
    classical = {
        key: {
            "outcome": {"label": "b", "latency_ms": 1},
            "confidence": 0.9,
            "raw_confidence": 0.9,
        }
    }
    cloud = {
        key: {
            "label": "a",
            "latency_ms": 100,
            "cloud_cost_usd": 0.001,
            "input_tokens": 100,
            "output_tokens": 1,
        }
    }
    local = {key: {"label": "b", "latency_ms": 10}}
    config = {
        "seed": 1,
        "uncertainty": {"replicates": 20},
        "routing": {
            "min_accuracy": 0.8,
            "max_accuracy_loss_vs_cloud": 0.02,
            "max_failure_rate": 0.01,
            "max_p95_latency_ms": 3000,
        },
    }
    report = analyze(
        "development", samples, ("a", "b"), classical, cloud, local, 0.5, config
    )
    assert report["adaptive_recommendation"] is None
    assert report["optimizer"]["selected_policy"] is None
    assert report["metrics"]["adaptive"]["accuracy"] == 0
    assert report["disagreements"]
