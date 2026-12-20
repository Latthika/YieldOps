import json
import sys

import pytest

from scripts import run_local_agent_benchmark as runner


def test_runner_writes_declared_metadata_without_overwriting(tmp_path, monkeypatch):
    output = tmp_path / "report.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "runner",
            "--model-revision",
            "a" * 40,
            "--environment",
            "local test",
            "--output",
            str(output),
        ],
    )
    monkeypatch.setattr(
        runner,
        "run_local_benchmark",
        lambda _: {"status": "completed", "model": "fixture"},
    )
    runner.main()
    report = json.loads(output.read_text())
    assert report["model_revision"] == "a" * 40
    assert report["agent_policy_status"] == "not_evaluated"
    assert "operator-declared" in report["metadata_provenance"]
    with pytest.raises(SystemExit):
        runner.main()


def test_runner_rejects_invalid_revision_before_benchmark(tmp_path, monkeypatch):
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "runner",
            "--model-revision",
            "main",
            "--environment",
            "test",
            "--output",
            str(tmp_path / "report"),
        ],
    )
    with pytest.raises(SystemExit):
        runner.main()
    assert not (tmp_path / "report").exists()
