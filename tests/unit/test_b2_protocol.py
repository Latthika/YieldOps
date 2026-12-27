"""Exercise the revised B2 gates without loading the official dataset."""

import sqlite3
from contextlib import closing

import pytest

from yieldops.evaluation import b2_protocol as b2


@pytest.fixture
def campaign(tmp_path):
    from yieldops.evaluation.b1_campaign import SETTINGS

    upstream = [{"text": f"training {i}", "category": "intent"} for i in range(10)]
    eligible = [{"text": f"test {i}", "category": "intent"} for i in range(3072)]
    train, dev = b2.development_split(upstream, 1)
    excluded = sorted(b2.row_id(r) for r in eligible[:77])
    spec = tmp_path / "spec.md"
    spec.write_text("synthetic statistical specification")
    scorer = tmp_path / "scorer.py"
    scorer.write_text("# synthetic placeholder for approved implementation")
    ledger = tmp_path / "b2-zero-shot.sqlite"
    schema = b2.schema_for(["intent"])
    envelope = b2.bound_manifest(
        {
            "version": 1,
            "stage": "frozen_pre_data",
            "implementation": b2.implementation(),
            "versions": b2.package_versions(),
            "settings": SETTINGS,
            "schema": schema,
            "labels": ["intent"],
            "split_seed": 1,
            "partitions": {
                "train": b2.partition_fingerprint(train),
                "development": b2.partition_fingerprint(dev),
            },
            "classical_conditions": {"LR-all": {"level": "all"}},
            "training_ids": {"LR-all": [b2.row_id(row) for row in train]},
            "test": {
                "excluded_ids": excluded,
                "excluded_fingerprint": b2.fingerprint(excluded),
                "eligible_count": 3072,
                "count": 2995,
            },
            "execution": {
                "ledger": str(ledger),
                "max_requests": 2995,
                "pricing": {},
                "max_local_reservation_micro_usd": b2.reservation_ceiling(schema, 2995),
            },
        }
    )
    approval = {
        "scope": "B2_OFFICIAL_TEST_READ_AND_LOCAL_PROMPT_RENDER_ONLY",
        "protocol_fingerprint": envelope["fingerprint"],
        "statistical_spec_sha256": b2.digest(spec.read_bytes()),
    }

    def reader(split, *_):
        return upstream if split == "train" else eligible + upstream[:7] + eligible[:1]

    return envelope, approval, spec, scorer, ledger, reader


def test_pre_data_gate(campaign):
    protocol, approval, spec, *_ = campaign
    for bad in ({}, approval | {"statistical_spec_sha256": "0" * 64}):
        with pytest.raises(ValueError, match="data access"):
            b2.materialize(
                protocol,
                bad,
                None,
                spec,
                reader=lambda *_: pytest.fail("read before approval"),
            )


@pytest.mark.parametrize("mode", ["approval", "prompt", "provider", "usage", "exhaust"])
def test_plan_and_ledger_guards(campaign, mode):
    protocol, approval, spec, scorer, ledger, reader = campaign
    plan, prompts = b2.materialize(protocol, approval, None, spec, reader=reader)
    assert len(prompts) == 2995 and {r["condition"] for r in prompts} == {"C0"}
    assert not {r["id"] for r in prompts} & set(
        protocol["manifest"]["test"]["excluded_ids"]
    )
    assert all('"examples":[]' in r["prompt"] for r in prompts)
    spend = {
        "scope": "B2_ZERO_SHOT_SPENDING",
        "plan_fingerprint": plan["fingerprint"],
        "model": b2.SETTINGS["model"],
        "max_requests": 2995,
        "retries": 0,
        "cap_micro_usd": round(plan["manifest"]["budget"]["reservation_usd"] * 1e6),
        "ledger": str(ledger),
        "pricing": {},
        "statistical_spec_sha256": approval["statistical_spec_sha256"],
        "scorer_sha256": b2.digest(scorer.read_bytes()),
    }
    calls = []

    def provider(*_):
        calls.append(1)
        if mode == "provider":
            raise RuntimeError("mock authentication")
        return {
            "output": '{"label":"intent"}',
            "input_tokens": 1 if mode != "usage" else 99999,
            "output_tokens": 1,
            "latency_ms": 0,
        }

    def execute():
        b2.execute_approved(
            protocol,
            plan,
            prompts,
            spend,
            ledger,
            lambda _: provider,
            statistics_spec=spec,
            approved_scorer_path=scorer,
        )

    if mode == "approval":
        spend["cap_micro_usd"] += 1
        with pytest.raises(ValueError, match="spending"):
            execute()
    elif mode == "prompt":
        prompts[0]["prompt"] += "changed"
        with pytest.raises(ValueError, match="scope"):
            execute()
    elif mode == "exhaust":
        execute()
        with pytest.raises(FileExistsError):
            execute()
    else:
        with pytest.raises(
            (ValueError, RuntimeError), match="over-reservation|authentication"
        ):
            execute()

    if mode in ("approval", "prompt"):
        assert not calls and not ledger.exists()
        return
    with closing(sqlite3.connect(ledger)) as db:
        counts = db.execute(
            "SELECT status, COUNT(*), SUM(reserved) FROM attempts GROUP BY status"
        ).fetchall()
    if mode == "exhaust":
        assert len(calls) == 2995
        assert counts == [("complete", 2995, spend["cap_micro_usd"])]
    else:
        assert len(calls) == 1 and counts[0][:2] == ("uncertain", 1)


def test_perfect_router_uses_only_complete_primary_outcomes():
    truth = {"a": "x", "b": "y", "c": "x"}
    classical = {"a": "x", "b": "x", "c": "y"}
    cloud = {"a": None, "b": "y", "c": None}
    assert b2.perfect_router_bound(truth, classical, cloud) == {
        "correct": 2,
        "count": 3,
        "accuracy": 2 / 3,
    }
    assert b2.perfect_router_bound(truth, classical, {"a": None}) is None


def test_recovery_preserves_all_attempts_and_reconstructs(campaign):
    protocol, approval, spec, scorer, ledger, reader = campaign
    plan, prompts = b2.materialize(protocol, approval, None, spec, reader=reader)
    cap = round(plan["manifest"]["budget"]["reservation_usd"] * 1e6)
    spend = {
        "scope": "B2_ZERO_SHOT_SPENDING",
        "plan_fingerprint": plan["fingerprint"],
        "model": b2.SETTINGS["model"],
        "max_requests": 2995,
        "retries": 0,
        "cap_micro_usd": cap,
        "ledger": str(ledger),
        "pricing": {},
        "statistical_spec_sha256": approval["statistical_spec_sha256"],
        "scorer_sha256": b2.digest(scorer.read_bytes()),
    }
    sent = set()

    def send(prompt, *_):
        assert prompt not in sent
        sent.add(prompt)
        if len(sent) == 1498:
            raise KeyboardInterrupt
        return {
            "output": '{"label":"intent"}',
            "input_tokens": 1,
            "output_tokens": 1,
            "latency_ms": 0,
        }

    def execute(resume=None):
        b2.execute_approved(
            protocol,
            plan,
            prompts,
            spend,
            ledger,
            lambda _: send,
            statistics_spec=spec,
            approved_scorer_path=scorer,
            resume=resume,
        )

    with pytest.raises(KeyboardInterrupt):
        execute()
    _, earlier, snapshot = b2.ledger_snapshot(ledger)
    assert len(earlier) == 1498
    resume = {
        "scope": "B2_RESUME_UNATTEMPTED_ONLY",
        "protocol_fingerprint": protocol["fingerprint"],
        "plan_fingerprint": plan["fingerprint"],
        "ledger": str(ledger),
        "ledger_snapshot": snapshot,
        "model": b2.SETTINGS["model"],
        "max_requests": 2995,
        "cap_micro_usd": cap,
        "retries": 0,
    }
    with pytest.raises(FileExistsError):
        execute()
    for key in ("plan_fingerprint", "ledger", "ledger_snapshot"):
        with pytest.raises(ValueError, match="resume"):
            execute(resume | {key: "unexpected"})
    with b2.exclusive_campaign(ledger), pytest.raises(BlockingIOError):
        execute(resume)
    assert b2.ledger_snapshot(ledger)[1] == earlier
    execute(resume)
    _, later, _ = b2.ledger_snapshot(ledger)
    assert len(later) == len(sent) == 2995
    assert sum(row[3] for row in later) == cap
    assert set(earlier) <= set(later)
    outcomes = b2.reconstruct_cloud(plan, ledger)
    assert sum(r["status"] == "valid" for r in outcomes.values()) == 2994
    assert outcomes[prompts[1497]["id"]]["status"] == "uncertain"
    from yieldops.evaluation.b2_statistics import evaluate

    truth = dict.fromkeys(outcomes, "intent")
    classical = {key: {"status": "valid", "label": "intent"} for key in truth}
    metrics = evaluate(
        truth, classical, outcomes, ["intent"], expected_count=len(truth)
    )
    assert metrics["evidence"] == "incomplete_operational"
    assert metrics["claude"]["outcomes"]["uncertain"] == 1
    assert metrics["claude"]["accuracy"] == 2994 / 2995
    assert metrics["paired_counts"]["classical_only"] == 1
    with pytest.raises(ValueError, match="resume"):
        execute(resume)


def test_expanded_nested_sizes_and_min_df():
    from yieldops.evaluation.b1_classical import SEEDS, nested_subsets
    from yieldops.evaluation.b2_classical import CAPS, conditions

    rows = [
        {"text": f"{label} row {i}", "category": label}
        for label, count in (("a", 75), ("b", 42))
        for i in range(count)
    ]
    fits = conditions(rows)
    assert len(fits) == 62 and fits == conditions(rows)
    for seed in SEEDS:
        historical = nested_subsets(rows, seed)
        previous = set()
        for cap in CAPS:
            a = fits[f"LR{cap}-{seed}-df1"][3]
            b = fits[f"LR{cap}-{seed}-df2"][3]
            ids = {b2.row_id(row) for row in a}
            assert (
                a == b and previous <= ids and len(ids) == min(cap, 75) + min(cap, 42)
            )
            assert {row["category"] for row in a} == {"a", "b"}
            if cap in historical:
                assert historical[cap] == a
            previous = ids
