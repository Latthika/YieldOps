import json
import sqlite3

import pytest

from scripts.benchmark_budget import BenchmarkBudget, BudgetExceeded
from scripts.synthetic_capture import capture_synthetic
from yieldops.inference.structured import BenchmarkStatus, validate_status


@pytest.mark.parametrize(
    ("text", "stop", "category"),
    [
        ('{"status":"ready"}', "end_turn", "valid"),
        ('\u0060\u0060\u0060json\\n{"status":"ready"}', "end_turn", "malformed_json"),
        ('{"status":', "end_turn", "malformed_json"),
        ('{"status":7}', "end_turn", "schema_mismatch"),
        ('{"status":"READY"}', "end_turn", "schema_mismatch"),
        ('{"status":"ready","private":"secret"}', "end_turn", "schema_mismatch"),
        ("{}", "end_turn", "schema_mismatch"),
        ("[]", "end_turn", "schema_mismatch"),
        ('{"status":', "max_tokens", "truncated"),
        ('{"status":"ready"}', "refusal", "unsupported_stop"),
    ],
)
def test_validation_diagnostics_do_not_include_values(text, stop, category):
    result = validate_status(text, stop, ["text"])
    assert result["category"] == category
    assert "secret" not in json.dumps(result)
    assert result["content_block_types"] == ["text"]


def test_schema_does_not_coerce():
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        BenchmarkStatus.model_validate({"status": 1})


def test_ledger_preserves_prior_attempt_and_cap(tmp_path):
    path = tmp_path / "budget.sqlite3"
    first = BenchmarkBudget(path, "model", 0.05)
    first.reserve(0.001241)
    resumed = BenchmarkBudget(path, "model", 0.05)
    resumed.reserve(0.00125, expected_attempts=1)
    with pytest.raises(BudgetExceeded):
        resumed.reserve(0.001, expected_attempts=1)
    assert resumed.snapshot()["attempts"] == 2
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT reserved FROM budget").fetchone()[0] == pytest.approx(
            0.002491
        )
    with pytest.raises(ValueError):
        BenchmarkBudget(path, "model", 0.06)


def test_capture_requires_private_directory_and_never_overwrites(tmp_path):
    directory = tmp_path / "private"
    request_id = "b0a34b3e-d870-418a-b788-5fc255fa41b2"
    path = capture_synthetic(directory, request_id, "synthetic")
    assert path.stat().st_mode & 0o077 == 0
    with pytest.raises(FileExistsError):
        capture_synthetic(directory, request_id, "replacement")
    directory.chmod(0o755)
    with pytest.raises(ValueError):
        capture_synthetic(directory, request_id, "synthetic")


@pytest.mark.parametrize(
    "text", ['{"status":"ready","status":"ready"}', '{"status":NaN}']
)
def test_nonstandard_json_is_rejected(text):
    assert validate_status(text, "end_turn", ["text"])["category"] == "malformed_json"
