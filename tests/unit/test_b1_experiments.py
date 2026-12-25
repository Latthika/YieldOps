import json
from pathlib import Path

import pytest

from yieldops.evaluation import b1_campaign as campaign
from yieldops.evaluation.b1_classical import (
    LEVELS,
    fit_classical,
    nearest_training,
    nested_subsets,
    row_id,
)
from yieldops.evaluation.banking77 import digest


def rows(prefix, count):
    return [
        {"text": f"{prefix} {label} common feature {i}", "category": label}
        for label in ("alpha", "beta")
        for i in range(count)
    ]


def draft_fixture():
    pytest.importorskip("sklearn")
    train, dev = rows("training", 22), rows("query", 3)
    config = {"dataset": {"labels": 2, "test_sha256": "synthetic-only"}, "seed": 123}
    env, requests = campaign.draft(train, dev, config, [], 2)
    return env, requests, train, dev


def approval_for(env, ledger):
    m = env["manifest"]
    return {
        "fingerprint": env["fingerprint"],
        "population": m["population"],
        "model": m["settings"]["model"],
        "cap_usd": m["budget"]["reservation_usd"],
        "max_requests": m["budget"]["requests"],
        "ledger": str(ledger.resolve()),
        "pricing": {
            k: m["budget"][k]
            for k in ("input_usd_per_million", "output_usd_per_million", "source")
        },
    }


def mock_provider(output):
    return lambda *_: {
        "output": output,
        "input_tokens": 10,
        "output_tokens": 2,
        "latency_ms": 1,
        "estimated_cost_usd": 0.00002,
    }


def test_nested_subsets_fit_only_condition():
    pytest.importorskip("sklearn")
    train = rows("training", 22)
    subset = nested_subsets(train, 123)
    assert subset == nested_subsets(train, 123)
    for n in LEVELS:
        assert len(subset[n]) == n * 2
        assert {
            k: sum(r["category"] == k for r in subset[n]) for k in ("alpha", "beta")
        } == {"alpha": n, "beta": n}
    for a, b in zip(LEVELS, LEVELS[1:], strict=False):
        assert set(map(row_id, subset[a])) < set(map(row_id, subset[b]))
    selected = [r | {"text": r["text"] + " selectedterm"} for r in subset[1]]
    model = fit_classical(selected)
    assert "selectedterm" in model.named_steps["tfidfvectorizer"].vocabulary_
    assert "excludedterm" not in model.named_steps["tfidfvectorizer"].vocabulary_


def test_lexical_ties_exact_and_zero():
    pytest.importorskip("sklearn")
    train = [
        {"text": "aaaa alpha", "category": "alpha"},
        {"text": "aaaa beta", "category": "beta"},
    ]
    dev = [
        {"text": "aaaa", "category": "alpha"},
        {"text": "A", "category": "beta"},
        train[0],
    ]
    result = nearest_training(train, dev, batch_size=1)
    assert result == nearest_training(train[::-1], dev, batch_size=2)
    assert result[0]["nearest_id"] == min(map(row_id, train))
    assert result[1]["zero_vector"] and result[1]["score"] == 0
    assert result[2]["exact"] and result[2]["score"] == pytest.approx(1)


def test_demo_matches_classical_subset_and_train_dev_disjoint():
    envelope, requests, train, dev = draft_fixture()
    m = envelope["manifest"]
    assert m["demonstration_ids"] == [
        row_id(r) for r in nested_subsets(train, campaign.PRIMARY_SEED)[1]
    ]
    assert not set(m["demonstration_ids"]) & set(m["query_ids"])
    assert set(m["query_ids"]) <= set(map(row_id, dev))
    for r in requests:
        payload = json.loads(r["prompt"].split("\n", 1)[1])
        assert len(payload["examples"]) == (2 if r["condition"] == "C1" else 0)


def test_approval_before_provider_and_fingerprint_invalidation(tmp_path):
    env, requests, *_ = draft_fixture()
    db = tmp_path / "ledger.sqlite"

    def blocked():
        pytest.fail("provider accessed before approval")

    with pytest.raises(ValueError, match="approval"):
        campaign.execute(env, requests, db, blocked)
    approval = approval_for(env, db)
    with pytest.raises(ValueError, match="budget"):
        campaign.execute(
            env, requests, db, blocked, approval=approval | {"cap_usd": 0.0}
        )
    edited = campaign.bound_manifest(env["manifest"] | {"metrics": "changed"})
    with pytest.raises(ValueError, match="approval"):
        campaign.execute(edited, requests, db, blocked, approval=approval)
    changed = [requests[0] | {"prompt": "changed"}, *requests[1:]]
    with pytest.raises(ValueError, match="fingerprints"):
        campaign.execute(env, changed, db, blocked, approval=approval)
    assert not db.exists()


def test_mock_execution_invalid_and_uncertain_resume(tmp_path):
    env, requests, *_ = draft_fixture()
    db = tmp_path / "ledger.sqlite"
    calls = []

    def provider(*args):
        calls.append(args)
        if len(calls) > 1:
            raise RuntimeError("injected failure")
        return mock_provider('{"label":"bad"}')()

    with pytest.raises(RuntimeError, match="injected failure"):
        campaign.execute(env, requests, db, lambda: provider, mock=True)
    with pytest.raises(ValueError, match="refusing repeat"):
        campaign.execute(
            env, requests, db, lambda: pytest.fail("duplicate attempt"), mock=True
        )
    assert len(calls) == 2


def test_reporting_aligns_preserves_invalid_and_missing():
    truth = {"id1": "alpha", "id2": "beta"}
    labels = ("alpha", "beta", "absent")
    records = [
        {"id": "id2", "condition": "B", "status": "invalid", "label": None},
        {"id": "id1", "condition": "A", "status": "ok", "label": "alpha"},
        {"id": "id1", "condition": "B", "status": "ok", "label": "alpha"},
    ]
    report = campaign.describe_results(truth, labels, records, ["A", "B"])
    assert not report["matched_complete"] and "oracle" not in report
    assert report["conditions"]["B"]["sample_count"] == 2
    assert report["conditions"]["B"]["invalid_output_rate"] == 0.5
    assert report["conditions"]["B"]["macro_f1"] == pytest.approx(1 / 3)
    with pytest.raises(ValueError, match="prediction ID"):
        campaign.describe_results(truth, labels, records + [records[0]], ["A", "B"])
    records.append({"id": "id2", "condition": "A", "status": "failed", "label": None})
    report = campaign.describe_results(truth, labels, records, ["A", "B"])
    assert report["paired"]["A vs B"]["both_same_correctness"] == 2
    assert (
        report["oracle"]["accuracy"]
        == report["oracle"]["best_individual_accuracy"]
        == 0.5
    )


def test_synthetic_final_dry_run_and_no_test_open(tmp_path, monkeypatch):
    env, requests, train, dev = draft_fixture()
    historical = rows("synthetic test", 2) + rows("excluded old", 1)
    excluded = sorted(map(row_id, historical[-2:]))
    upstream = train + dev
    manifest = env["manifest"]
    manifest["future_test"] = {
        "eligible_count": 6,
        "count": 4,
        "excluded_ids": excluded,
        "excluded_fingerprint": campaign.fingerprint(excluded),
    }
    # Synthetic fixture verifier supplies disjoint, known partitions.
    from yieldops.evaluation import banking77

    monkeypatch.setattr(banking77, "development_split", lambda *_: (train, dev))
    env = campaign.bound_manifest(manifest)

    def data_loader(split, _cache, _manifest):
        return {"test": historical, "train": upstream}[split]

    monkeypatch.setattr(
        campaign, "read_verified", lambda *_: pytest.fail("official file opened")
    )
    with pytest.raises(ValueError, match="explicit final-data"):
        campaign.load_final_population(env, None, Path("."))
    draft_records = campaign.execute(
        env,
        requests,
        tmp_path / "development.sqlite",
        lambda: mock_provider('{"label":"alpha"}'),
        mock=True,
    )
    assert len(draft_records) == 8
    classical = {
        "LR1-20261226": {
            "level": 1,
            "seed": campaign.PRIMARY_SEED,
            "training_fingerprint": digest(
                "\n".join(
                    map(row_id, nested_subsets(train, campaign.PRIMARY_SEED)[1])
                ).encode()
            ),
        }
    }
    review = {
        "approved_draft": env["fingerprint"],
        "statistical_spec_sha256": "a" * 64,
        "classical_conditions": classical,
        "development_report": {
            "experiment_fingerprint": env["fingerprint"],
            "provenance": "mock",
            "matched_complete": True,
            "population_ids": manifest["query_ids"],
            "conditions": {
                n: {"missing": 0, "sample_count": 4, "statuses": {"ok": 4}}
                for n in ("LR1-20261226", "C0", "C1")
            },
        },
    }
    with pytest.raises(ValueError, match="reviewed live"):
        campaign.freeze(env, review, tmp_path / "frozen.json")
    # Explicit synthetic stand-in for a reviewed live report; no real provider.
    review["development_report"]["provenance"] = "live"
    frozen = campaign.freeze(env, review, tmp_path / "frozen.json")
    with pytest.raises(FileExistsError):
        campaign.freeze(env, review, tmp_path / "frozen.json")

    def statistics(*_):
        return {"synthetic_scoring_hook_called": True}

    monkeypatch.setattr(campaign, "read_verified", data_loader)
    approved = {
        "population": "final",
        "frozen_fingerprint": frozen["fingerprint"],
        "statistical_spec_sha256": "a" * 64,
    }
    final, receipt = campaign.load_final_population(
        frozen, approved, Path("."), statistics=statistics
    )
    assert len(final) == 4 and not set(map(row_id, final)) & set(excluded)
    plan, final_requests = campaign.final_plan(frozen, final, train, receipt)
    report = campaign.compare_campaign(
        plan,
        final_requests,
        final,
        train,
        classical,
        tmp_path / "final.sqlite",
        lambda: mock_provider('{"label":"alpha"}'),
        tmp_path / "final",
        mock=True,
        statistics=statistics,
    )
    assert report["matched_complete"] and report["provenance"] == "mock"
    assert report["user_statistics"]["synthetic_scoring_hook_called"]
    with pytest.raises(FileExistsError):
        campaign.compare_campaign(
            plan,
            final_requests,
            final,
            train,
            classical,
            tmp_path / "final.sqlite",
            lambda: pytest.fail("overwrites prior run"),
            tmp_path / "final",
            mock=True,
            statistics=statistics,
        )
