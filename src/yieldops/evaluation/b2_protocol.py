"""Zero-shot B2 pre-data protocol and guarded request materialization."""

import fcntl
import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from yieldops.evaluation.b1_campaign import (
    ROOT,
    SETTINGS,
    bound_manifest,
    cost_plan,
    digest,
    fingerprint,
    implementation_fingerprint,
    package_versions,
    partition_fingerprint,
    prompt_for,
    schema_for,
    training_conditions,
    verified_manifest,
)
from yieldops.evaluation.b1_classical import indexed, nested_subsets, row_id
from yieldops.evaluation.b2_classical import frozen_conditions
from yieldops.evaluation.banking77 import (
    development_split,
    heldout_without_overlap,
    read_verified,
)

V1 = "9b8056f2aa690728f2676c0903dd0950ec893060967db69fec255b443b0ca038"
PARENT = "2424d4ef26a4809928a0264aa2f370c08498d808c62141450fd7eaecb29d2026"
COUNT = 2995
PROMPT_LIMIT = 16_000


def training_ids(training, conditions):
    return {
        name: [
            row_id(row)
            for row in (
                training
                if spec["level"] == "all"
                else nested_subsets(training, spec["seed"])[spec["level"]]
            )
        ]
        for name, spec in conditions.items()
    }


def implementation():
    return fingerprint(
        {
            "b1": implementation_fingerprint(),
            "b2": digest(Path(__file__).read_bytes()),
            "classical": digest(
                Path(__file__).with_name("b2_classical.py").read_bytes()
            ),
            "report": digest(Path(__file__).with_name("b2_report.py").read_bytes()),
            "statistics": digest(
                Path(__file__).with_name("b2_statistics.py").read_bytes()
            ),
            "runner": digest((ROOT / "scripts/run_b2_evaluation.py").read_bytes()),
            "materializer": digest(
                (ROOT / "scripts/prepare_b2_zero_shot.py").read_bytes()
            ),
        }
    )


def reservation_ceiling(schema, count):
    schema_bytes = len(json.dumps(schema).encode())
    # Frozen rates: one microdollar per input token and five per output token.
    return count * (
        4 * PROMPT_LIMIT + schema_bytes + 1024 + 5 * SETTINGS["max_output_tokens"]
    )


def proposed_protocol(parent, training, ledger):
    old = verified_manifest(parent)
    if (
        parent["fingerprint"] != PARENT
        or old["implementation"] != implementation_fingerprint()
    ):
        raise ValueError("unexpected B1 parent or implementation")
    if old["partitions"]["train"] != partition_fingerprint(training):
        raise ValueError("unexpected training partition")
    conditions = training_conditions(training)
    if conditions != old["classical_conditions"]:
        raise ValueError("classical training conditions changed")
    ledger = ledger.resolve()
    if ledger.is_relative_to(ROOT) or ledger.name != "b2-zero-shot.sqlite":
        raise ValueError("use a dedicated private B2 ledger")
    labels = old["labels"]
    schema = schema_for(labels)
    expanded = frozen_conditions(training)
    return bound_manifest(
        {
            "version": 1,
            "stage": "frozen_pre_data",
            "parent": PARENT,
            "previous_protocol": V1,
            "protocol_revision": 2,
            "statistical_spec_sha256": digest(
                (ROOT / "docs/B2_STATISTICS.md").read_bytes()
            ),
            "scorer_sha256": digest(
                Path(__file__).with_name("b2_statistics.py").read_bytes()
            ),
            "scope_decision": (
                "Development only: defer full few-shot. It added 3 correct answers on "
                "153 common B1 examples and cost roughly 2.32 times as much per completion. "
                "Its held-out benefit is unknown."
            ),
            "primary": ["LR-all-df2", "C0"],
            "secondary": [name for name in expanded if name != "LR-all-df2"],
            "settings": SETTINGS,
            "labels": labels,
            "prompt_template": prompt_for("__QUERY_TEXT__", labels, []),
            "schema": schema,
            "classical": old["classical"],
            "classical_conditions": conditions,
            "expanded_classical_conditions": expanded,
            "training_ids": training_ids(training, conditions),
            "dataset": old["dataset"],
            "split_seed": old["split_seed"],
            "partitions": old["partitions"],
            "test": old["future_test"],
            "exclusions": (
                "Verify pinned official CSV. Normalize text with NFKC, casefold and "
                "collapse whitespace. Reject conflicting duplicate labels. Deduplicate "
                "and remove all official-training overlaps, then remove all 77 historical "
                "held-out IDs. Sort remaining IDs and validate size and label coverage."
            ),
            "metrics": {
                "accuracy": "Correct / 2995 planned examples.",
                "macro_f1": "Mean over all 77 fixed labels, with zero if 2TP+FP+FN is zero.",
                "outcomes": (
                    "Keep invalid, missing, failed and uncertain counts distinct; each "
                    "gets no credit and remains in the planned denominator."
                ),
                "secondary": "Report all five fixed seeds at caps 1, 5, 10, 20, 40 and 70, at each min_df.",
                "oracle": (
                    "Primary models only. On complete paired evidence, count an example "
                    "as correct if either primary model is correct, divided by 2995. "
                    "Qualify incomplete operational bounds and report unresolved sensitivity."
                ),
                "uncertainty": "Paired true-label stratified percentile intervals, 10000 draws, seed 20261231.",
                "decision_margin": 0.02,
            },
            "execution": {
                "ledger": str(ledger),
                "max_requests": COUNT,
                "retries": 0,
                "max_local_reservation_micro_usd": reservation_ceiling(schema, COUNT),
                "expected_cost_basis": {
                    "b1_completed_zero_shot": 153,
                    "input_tokens": 230730,
                    "output_tokens": 1952,
                },
                "pricing": {
                    k: old["budget"][k]
                    for k in (
                        "input_usd_per_million",
                        "output_usd_per_million",
                        "source",
                    )
                },
                "safeguards": (
                    "Pre-data owner authorization for this fingerprint, verified scorer "
                    "approval, then separate spending approval for the exact rendered "
                    "plan. Reserve each request durably before sending. No duplicate, "
                    "uncertain replay, retries or fallback. Resume requires fresh authorization bound "
                    "to the original ledger and exact attempt state. Stop on configuration mismatch, "
                    "provider error, quota breach or usage above reservation."
                ),
            },
            "versions": package_versions(),
            "implementation": implementation(),
        }
    )


def approved_statistics(path, expected):
    return len(expected) == 64 and digest(path.read_bytes()) == expected


def materialize(
    envelope,
    approval,
    cache,
    statistics_spec,
    *,
    reader=read_verified,
    include_population=False,
):
    m = verified_manifest(envelope)
    stat_hash = approval.get("statistical_spec_sha256", "")
    if (
        m["stage"] != "frozen_pre_data"
        or m["implementation"] != implementation()
        or m["versions"] != package_versions()
        or approval
        != {
            "scope": "B2_OFFICIAL_TEST_READ_AND_LOCAL_PROMPT_RENDER_ONLY",
            "protocol_fingerprint": envelope["fingerprint"],
            "statistical_spec_sha256": stat_hash,
        }
        or (
            m.get("protocol_revision") == 2
            and stat_hash != m["statistical_spec_sha256"]
        )
        or not approved_statistics(statistics_spec, stat_hash)
    ):
        raise ValueError(
            "approved protocol, statistical specification and data access required"
        )
    spec = m["test"]
    excluded = set(spec["excluded_ids"])
    if (
        len(excluded) != 77
        or len(excluded) != len(spec["excluded_ids"])
        or spec["eligible_count"] != 3072
        or spec["count"] != COUNT
        or fingerprint(sorted(excluded)) != spec["excluded_fingerprint"]
    ):
        raise ValueError("historical exclusions mismatch")
    upstream = reader("train", cache, m)
    train, dev = development_split(upstream, m["split_seed"])
    if (
        m["partitions"]
        != {
            "train": partition_fingerprint(train),
            "development": partition_fingerprint(dev),
        }
        or training_ids(train, m["classical_conditions"]) != m["training_ids"]
    ):
        raise ValueError("training inputs changed")
    if (
        m.get("protocol_revision") == 2
        and frozen_conditions(train) != m["expanded_classical_conditions"]
    ):
        raise ValueError("expanded training IDs changed")
    eligible, removed = heldout_without_overlap(reader("test", cache, m), upstream)
    by_id = indexed(eligible)
    if (
        removed != 8
        or len(by_id) != spec["eligible_count"]
        or not excluded <= set(by_id)
    ):
        raise ValueError("official test eligibility or exclusion mismatch")
    ids = sorted(set(by_id) - excluded)
    if len(ids) != COUNT or {by_id[i]["category"] for i in ids} != set(m["labels"]):
        raise ValueError("reserved population mismatch")
    prompts = []
    for key in ids:
        prompt = prompt_for(by_id[key]["text"], m["labels"], [])
        if len(prompt) > PROMPT_LIMIT:
            raise ValueError("prompt exceeds existing request schema")
        prompts.append(
            {
                "id": key,
                "condition": "C0",
                "prompt": prompt,
                "prompt_sha256": digest(prompt.encode()),
            }
        )
    budget = cost_plan(prompts, m["schema"])
    if (
        round(budget["reservation_usd"] * 1e6)
        > m["execution"]["max_local_reservation_micro_usd"]
    ):
        raise ValueError("reservation exceeds pre-data ceiling")
    plan = bound_manifest(
        {
            "version": 1,
            "protocol_fingerprint": envelope["fingerprint"],
            "statistical_spec_sha256": stat_hash,
            "population_fingerprint": partition_fingerprint([by_id[i] for i in ids]),
            "requests": [
                {k: v for k, v in row.items() if k != "prompt"} for row in prompts
            ],
            "budget": budget,
        }
    )
    if include_population:
        return plan, prompts, [by_id[i] for i in ids], train
    return plan, prompts


def execute_approved(
    protocol,
    plan,
    prompts,
    approval,
    ledger,
    provider_factory,
    *,
    statistics_spec,
    approved_scorer_path,
    resume=None,
):
    """Reserve and record C0 attempts after explicit exact-plan spending approval."""
    import math
    from contextlib import closing

    from yieldops.evaluation.b1_campaign import parse_label
    from yieldops.evaluation.experiment_ledger import ExperimentLedger

    m = verified_manifest(protocol)
    final = verified_manifest(plan)
    budget = cost_plan(prompts, m["schema"])
    limit = m["execution"]["max_requests"]
    cap = round(budget["reservation_usd"] * 1e6)
    receipt = [
        {
            "id": r["id"],
            "condition": "C0",
            "prompt_sha256": digest(r["prompt"].encode()),
        }
        for r in prompts
    ]
    if (
        m["stage"] != "frozen_pre_data"
        or m["implementation"] != implementation()
        or m["versions"] != package_versions()
        or m["settings"] != SETTINGS
        or m["schema"] != schema_for(m["labels"])
        or final["protocol_fingerprint"] != protocol["fingerprint"]
        or final["requests"] != receipt
        or final["budget"] != budget
        or len(prompts) != limit
        or len({r["id"] for r in prompts}) != limit
        or any(
            r["condition"] != "C0" or len(r["prompt"]) > PROMPT_LIMIT for r in prompts
        )
        or cap > m["execution"]["max_local_reservation_micro_usd"]
        or str(ledger.resolve()) != m["execution"]["ledger"]
        or ledger.resolve().is_relative_to(ROOT)
    ):
        raise ValueError("execution plan differs from the frozen scope")
    if (
        approval
        != {
            "scope": "B2_ZERO_SHOT_SPENDING",
            "plan_fingerprint": plan["fingerprint"],
            "model": SETTINGS["model"],
            "max_requests": limit,
            "retries": 0,
            "cap_micro_usd": cap,
            "ledger": str(ledger.resolve()),
            "pricing": m["execution"]["pricing"],
            "statistical_spec_sha256": final["statistical_spec_sha256"],
            "scorer_sha256": approval.get("scorer_sha256"),
        }
        or (
            m.get("protocol_revision") == 2
            and (
                final["statistical_spec_sha256"] != m["statistical_spec_sha256"]
                or approval.get("scorer_sha256") != m["scorer_sha256"]
            )
        )
        or not approved_statistics(statistics_spec, final["statistical_spec_sha256"])
        or not approved_statistics(
            approved_scorer_path, approval.get("scorer_sha256") or ""
        )
    ):
        raise ValueError("separate spending and scorer approval required")
    reservations = [
        round(cost_plan([r], m["schema"])["reservation_usd"] * 1e6) for r in prompts
    ]
    if sum(reservations) != cap:
        raise ValueError("request reservations do not reconcile")

    with exclusive_campaign(ledger):
        attempted = prepare_ledger(
            protocol, plan, ledger, resume, cap, limit, prompts, reservations
        )
        provider = None
        try:
            with closing(ExperimentLedger(ledger)) as store:
                for row, amount in zip(prompts, reservations, strict=True):
                    key = row["id"]
                    if key in attempted:
                        continue
                    store.reserve(
                        plan["fingerprint"], key, SETTINGS["model"], amount, cap, limit
                    )
                    try:
                        if provider is None:
                            provider = provider_factory(cap / 1e6)
                        raw = provider(row["prompt"], m["schema"], SETTINGS)
                        i, o = raw["input_tokens"], raw["output_tokens"]
                        latency = raw["latency_ms"]
                        if (
                            type(i) is not int
                            or i < 0
                            or type(o) is not int
                            or not 0 <= o <= SETTINGS["max_output_tokens"]
                            or i + 5 * o > amount
                            or not math.isfinite(latency)
                            or latency < 0
                        ):
                            raise ValueError("invalid or over-reservation usage")
                        label = parse_label(raw["output"], m["labels"])
                        result = {
                            "label": label,
                            "status": "ok" if label is not None else "invalid",
                            "input_tokens": i,
                            "output_tokens": o,
                            "latency_ms": latency,
                            "estimated_cost_usd": (i + 5 * o) / 1e6,
                            "attempts": 1,
                            "retries": 0,
                        }
                    except Exception as exc:
                        # A classified HTTP rejection has a known failed outcome.
                        error = getattr(
                            getattr(exc, "telemetry", None), "error_type", None
                        )
                        known = error in {
                            "authentication",
                            "invalid_request",
                            "rate_limited",
                        }
                        store.finish(
                            plan["fingerprint"],
                            key,
                            SETTINGS["model"],
                            "failed" if known else "uncertain",
                            {"error_type": error} if known else None,
                        )
                        raise
                    except BaseException:
                        store.finish(
                            plan["fingerprint"], key, SETTINGS["model"], "uncertain"
                        )
                        raise
                    store.finish(
                        plan["fingerprint"], key, SETTINGS["model"], "complete", result
                    )
        finally:
            if provider is not None and hasattr(provider, "close"):
                provider.close()


def perfect_router_bound(truth, classical, cloud):
    """Descriptive accuracy bound on the same two complete primary populations."""
    if not truth or set(truth) != set(classical) or set(truth) != set(cloud):
        return None
    # Invalid outputs remain incorrect. Absent or uncertain attempts must be
    # left out of the input maps and suppress this full-population bound.
    correct = sum(
        classical[key] == label or cloud[key] == label for key, label in truth.items()
    )
    return {"correct": correct, "count": len(truth), "accuracy": correct / len(truth)}


@contextmanager
def exclusive_campaign(ledger):
    lock = ledger.with_name(ledger.name + ".lock")
    fd = os.open(lock, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


def ledger_snapshot(ledger):
    if not ledger.is_file() or ledger.is_symlink():
        raise ValueError("original ledger required")
    from contextlib import closing

    with closing(sqlite3.connect(ledger.as_uri() + "?mode=ro", uri=True)) as db:
        budgets = db.execute("SELECT * FROM budgets").fetchall()
        rows = db.execute("SELECT * FROM attempts ORDER BY item").fetchall()
    identity = ledger.stat()
    return budgets, rows, fingerprint([identity.st_dev, identity.st_ino, budgets, rows])


def prepare_ledger(protocol, plan, ledger, resume, cap, limit, prompts, reservations):
    if resume is None:
        fd = os.open(ledger, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
        return set()
    budgets, rows, state = ledger_snapshot(ledger)
    expected = {
        "scope": "B2_RESUME_UNATTEMPTED_ONLY",
        "protocol_fingerprint": protocol["fingerprint"],
        "plan_fingerprint": plan["fingerprint"],
        "ledger": str(ledger),
        "ledger_snapshot": state,
        "model": SETTINGS["model"],
        "max_requests": limit,
        "cap_micro_usd": cap,
        "retries": 0,
    }
    if resume != expected or budgets != [(plan["fingerprint"], cap, limit)]:
        raise ValueError("explicit matching resume authorization required")
    amounts = {
        row["id"]: amount for row, amount in zip(prompts, reservations, strict=True)
    }
    attempted = set()
    for experiment, item, model, reserved, status, result in rows:
        if (
            experiment != plan["fingerprint"]
            or model != SETTINGS["model"]
            or amounts.get(item) != reserved
            or item in attempted
            or status not in {"reserved", "uncertain", "failed", "complete"}
            or (status == "complete")
            != bool(result and json.loads(result).get("status") in {"ok", "invalid"})
        ):
            raise ValueError("unexpected historical ledger attempt")
        attempted.add(item)
    if len(rows) >= limit or sum(row[3] for row in rows) >= cap:
        raise ValueError("request or spending limit exhausted")
    return attempted


def reconstruct_cloud(plan, ledger):
    final = verified_manifest(plan)
    budgets, rows, _ = ledger_snapshot(ledger)
    request_ids = {row["id"] for row in final["requests"]}
    cap = round(final["budget"]["reservation_usd"] * 1e6)
    if budgets != [(plan["fingerprint"], cap, len(request_ids))]:
        raise ValueError("ledger budget does not match report plan")
    outcomes = {}
    for experiment, item, model, _, status, payload in rows:
        if (
            experiment != plan["fingerprint"]
            or model != SETTINGS["model"]
            or item not in request_ids
            or item in outcomes
        ):
            raise ValueError("ledger does not match report plan")
        if status == "complete":
            result = json.loads(payload)
            outcomes[item] = result | {
                "status": {"ok": "valid", "invalid": "invalid"}[result["status"]]
            }
        else:
            outcomes[item] = {
                "status": "uncertain" if status == "reserved" else status,
                "label": None,
            }
    return {
        item: outcomes.get(item, {"status": "missing", "label": None})
        for item in sorted(request_ids)
    }
