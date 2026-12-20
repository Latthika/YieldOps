"""Run matched task-quality and performance trials against a selected API."""

import argparse
import asyncio
import hashlib
import json
import math
import os
import random
from pathlib import Path
from statistics import median

import httpx

from scripts.evaluate_task_quality import DEFAULT_DATASET
from yieldops.evaluation.task_sweep import (
    PROMPT_FORMATS,
    run_task_trial,
    validate_examples,
)


def evidence_provenance(results: list[dict]) -> dict[str, str | int]:
    """Only label model evidence measured when a verified response was scored."""
    trials = [trial for level in results for trial in level["trials"]]
    attempts = sum(trial["requests"] for trial in trials)
    verified = sum(trial["successful_requests"] for trial in trials)
    if not 0 <= verified <= attempts:
        raise ValueError("inconsistent verified response count")
    provenance = "measured" if verified else "unknown"
    return {
        "performance_provenance": provenance,
        "quality_metric_provenance": provenance,
        "attempted_requests": attempts,
        "verified_model_responses": verified,
    }


def resolve_dataset_provenance(
    bundled: bool, declared: str | None, source: str | None
) -> tuple[str, str | None]:
    """Keep bundled fixtures synthetic and require a source for representative data."""
    if bundled and declared not in (None, "synthetic"):
        raise ValueError("the bundled dataset is synthetic")
    if declared == "representative" and not (source and source.strip()):
        raise ValueError("representative data requires a reviewed source reference")
    return (
        declared or ("synthetic" if bundled else "unknown"),
        source or ("bundled manually authored examples" if bundled else None),
    )


async def warmup_model(client: httpx.AsyncClient, model: str, count: int) -> int:
    """Verify warmup responses without including them in trial measurements."""
    if not 0 <= count <= 10:
        raise ValueError("warmup count must be between 0 and 10")
    for _ in range(count):
        response = await client.post(
            "/v1/inference",
            json={
                "prompt": "Reply with the word ready.",
                "model_name": model,
                "task_category": "question_answering",
                "temperature": 0,
                "top_p": 1,
                "max_output_tokens": 16,
            },
        )
        response.raise_for_status()
        payload = response.json()
        telemetry = payload.get("telemetry", {})
        if (
            payload.get("model_name") != model
            or telemetry.get("provenance") != "measured"
            or telemetry.get("success") is not True
        ):
            raise ValueError("warmup did not verify the requested model")
    return count


async def sweep(
    client,
    examples,
    model,
    levels,
    repetitions,
    summary_lcs_min,
    hourly_usd,
    prompt_format="direct",
    trial_order="sequential",
    order_seed=42,
):
    validate_examples(examples)
    if prompt_format not in PROMPT_FORMATS:
        raise ValueError("unknown prompt format")
    if not levels or len(set(levels)) != len(levels) or not 1 <= repetitions <= 10:
        raise ValueError("invalid sweep settings")
    if any(not 1 <= level <= 16 for level in levels):
        raise ValueError("concurrency must be between 1 and 16")
    if trial_order not in {"sequential", "interleaved"}:
        raise ValueError("unknown trial order")
    if not 0 <= summary_lcs_min <= 1 or (
        hourly_usd is not None and (not math.isfinite(hourly_usd) or hourly_usd < 0)
    ):
        raise ValueError("invalid quality threshold or hourly rate")
    trials_by_level = {level: [] for level in levels}
    if trial_order == "sequential":
        schedule = [(level, rep) for level in levels for rep in range(repetitions)]
    else:
        rng = random.Random(order_seed)
        schedule = []
        for rep in range(repetitions):
            order = list(levels)
            rng.shuffle(order)
            schedule.extend((level, rep) for level in order)
    for sequence, (level, repetition) in enumerate(schedule, 1):
        trial = await run_task_trial(
            client, examples, model, level, summary_lcs_min, prompt_format
        )
        trial["repetition"] = repetition + 1
        trial["execution_sequence"] = sequence
        cost = (
            trial["elapsed_seconds"] * hourly_usd / 3600
            if hourly_usd is not None
            else None
        )
        trial["estimated_cost_per_correct_task_usd"] = (
            cost / trial["correct_tasks"]
            if cost is not None and trial["correct_tasks"]
            else None
        )
        trials_by_level[level].append(trial)
    results = []
    for level in levels:
        trials = trials_by_level[level]
        results.append(
            {
                "concurrency": level,
                "median_client_p95_ms": median(t["client_p95_ms"] for t in trials),
                "median_requests_per_second": median(
                    t["requests_per_second"] for t in trials
                ),
                "trials": trials,
            }
        )
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--model-revision")
    parser.add_argument("--hardware", help="Operator-declared hardware identifier")
    parser.add_argument("--serving-engine", help="Engine and version identifier")
    parser.add_argument("--allocation", help="Resource allocation identifier")
    parser.add_argument("--prompt-format", choices=PROMPT_FORMATS, default="direct")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument(
        "--dataset-provenance",
        choices=("synthetic", "representative", "unknown"),
        help="Operator-declared provenance for a custom dataset",
    )
    parser.add_argument("--dataset-source", help="Dataset origin and review reference")
    parser.add_argument("--concurrency", type=int, nargs="+", default=[1, 2, 4])
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument(
        "--trial-order", choices=("sequential", "interleaved"), default="interleaved"
    )
    parser.add_argument("--order-seed", type=int, default=42)
    parser.add_argument(
        "--warmup-requests",
        type=int,
        choices=range(0, 11),
        default=1,
        help="Verified requests excluded from trial timing and quality",
    )
    parser.add_argument("--summary-lcs-min", type=float, required=True)
    parser.add_argument(
        "--hourly-usd", type=float, help="Optional supplied allocation rate per hour"
    )
    parser.add_argument("--rate-source", help="Source of the supplied hourly rate")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    bundled = args.dataset.resolve() == DEFAULT_DATASET
    try:
        dataset_provenance, dataset_source = resolve_dataset_provenance(
            bundled, args.dataset_provenance, args.dataset_source
        )
    except ValueError as exc:
        parser.error(str(exc))
    if args.rate_source and args.hourly_usd is None:
        parser.error("--rate-source requires --hourly-usd")
    if args.output.exists():
        parser.error("output already exists")
    raw = args.dataset.read_bytes()
    examples = [json.loads(line) for line in raw.decode().splitlines() if line.strip()]
    token = os.environ.get("YIELDOPS_CLIENT_API_KEY", "")
    headers = {"Authorization": f"Bearer {token}"} if token else {}

    async def run():
        async with httpx.AsyncClient(
            base_url=args.base_url, headers=headers, timeout=120
        ) as client:
            warmed = await warmup_model(client, args.model, args.warmup_requests)
            results = await sweep(
                client,
                examples,
                args.model,
                args.concurrency,
                args.repetitions,
                args.summary_lcs_min,
                args.hourly_usd,
                args.prompt_format,
                args.trial_order,
                args.order_seed,
            )
            return warmed, results

    warmed, results = asyncio.run(run())
    report = {
        "model": args.model,
        "model_revision": args.model_revision,
        "warmup_requests": warmed,
        "trial_order": args.trial_order,
        "order_seed": args.order_seed if args.trial_order == "interleaved" else None,
        "environment": {
            key: value
            for key, value in {
                "hardware": args.hardware,
                "serving_engine": args.serving_engine,
                "allocation": args.allocation,
            }.items()
            if value
        },
        **evidence_provenance(results),
        "prompt_format": args.prompt_format,
        "dataset_sha256": hashlib.sha256(raw).hexdigest(),
        "dataset_provenance": dataset_provenance,
        "dataset_source": dataset_source,
        "generation_settings": {"temperature": 0, "top_p": 1, "max_output_tokens": 128},
        "correctness_rules": {
            "structured_extraction": "exact fields",
            "question_answering": "normalized exact match",
            "summarization_min_lcs_f1": args.summary_lcs_min,
        },
        "cost_assumptions": {
            "hourly_usd": args.hourly_usd,
            "rate_source": args.rate_source,
            "method": "elapsed wall time times supplied hourly rate; excludes idle time outside trial",
            "provenance": "estimated",
        },
        "timing_scope": "client request time after semaphore acquisition; throughput includes all attempts",
        "limits": "Trial order is recorded. Reference overlap is exploratory. No production recommendation.",
        "results": results,
    }
    with args.output.open("x") as output:
        output.write(json.dumps(report, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
