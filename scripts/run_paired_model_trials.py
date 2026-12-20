"""Alternate bounded trials across two already-running YieldOps endpoints."""

import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
from statistics import median

import httpx

from scripts.evaluate_task_quality import DEFAULT_DATASET
from scripts.run_task_quality_sweep import warmup_model
from yieldops.evaluation.task_sweep import run_task_trial, validate_examples
from yieldops.evaluation.trial_order import paired_trial_order


async def run_paired(clients, models, examples, repetitions, seed, concurrency):
    validate_examples(examples)
    schedule = paired_trial_order(list(models), repetitions, seed)
    if not 1 <= concurrency <= 16:
        raise ValueError("concurrency must be between 1 and 16")
    for variant in models:
        await warmup_model(clients[variant], models[variant], 1)
    trials = {variant: [] for variant in models}
    for sequence, (variant, repetition) in enumerate(schedule, 1):
        trial = await run_task_trial(
            clients[variant], examples, models[variant], concurrency, 0.7
        )
        trial.update(repetition=repetition, execution_sequence=sequence)
        trials[variant].append(trial)
    return {
        variant: {
            "concurrency": concurrency,
            "median_client_p95_ms": median(t["client_p95_ms"] for t in rows),
            "median_requests_per_second": median(
                t["requests_per_second"] for t in rows
            ),
            "trials": rows,
        }
        for variant, rows in trials.items()
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for variant in ("baseline", "candidate"):
        parser.add_argument(f"--{variant}-url", required=True)
        parser.add_argument(f"--{variant}-model", required=True)
        parser.add_argument(f"--{variant}-revision", required=True)
    parser.add_argument("--hardware", required=True)
    parser.add_argument("--serving-engine", required=True)
    parser.add_argument("--allocation", required=True)
    parser.add_argument("--repetitions", type=int, default=4)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--concurrency", type=int, default=1)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.baseline_url.rstrip("/") == args.candidate_url.rstrip("/"):
        parser.error("use distinct already-running endpoints")
    if args.baseline_model == args.candidate_model:
        parser.error("use distinct model identifiers")
    paths = {v: args.output_dir / f"{v}.json" for v in ("baseline", "candidate")}
    if any(p.exists() for p in paths.values()):
        parser.error("output files already exist")
    raw = DEFAULT_DATASET.read_bytes()
    examples = [json.loads(line) for line in raw.decode().splitlines() if line.strip()]
    models = {v: getattr(args, f"{v}_model") for v in paths}
    token = os.environ.get("YIELDOPS_CLIENT_API_KEY", "")

    async def run():
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        async with (
            httpx.AsyncClient(
                base_url=args.baseline_url, headers=headers, timeout=120
            ) as baseline,
            httpx.AsyncClient(
                base_url=args.candidate_url, headers=headers, timeout=120
            ) as candidate,
        ):
            return await run_paired(
                {"baseline": baseline, "candidate": candidate},
                models,
                examples,
                args.repetitions,
                args.seed,
                args.concurrency,
            )

    results = asyncio.run(run())
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for variant, path in paths.items():
        rows = results[variant]["trials"]
        verified = sum(t["successful_requests"] for t in rows)
        report = {
            "model": models[variant],
            "model_revision": getattr(args, f"{variant}_revision"),
            "warmup_requests": 1,
            "trial_order": "interleaved",
            "order_seed": args.seed,
            "performance_provenance": "measured" if verified else "unknown",
            "quality_metric_provenance": "measured" if verified else "unknown",
            "verified_model_responses": verified,
            "attempted_requests": sum(t["requests"] for t in rows),
            "dataset_sha256": hashlib.sha256(raw).hexdigest(),
            "dataset_provenance": "synthetic",
            "dataset_source": "bundled manually authored examples",
            "generation_settings": {
                "temperature": 0,
                "top_p": 1,
                "max_output_tokens": 128,
            },
            "correctness_rules": {
                "structured_extraction": "exact fields",
                "question_answering": "normalized exact match",
                "summarization_min_lcs_f1": 0.7,
            },
            "prompt_format": "direct",
            "environment": {
                "hardware": args.hardware,
                "serving_engine": args.serving_engine,
                "allocation": args.allocation,
            },
            "cost_assumptions": {"hourly_usd": None, "provenance": "estimated"},
            "limits": "Sequential requests across pre-existing endpoints; shared hardware is operator declared.",
            "results": [results[variant]],
        }
        with path.open("x") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")


if __name__ == "__main__":
    main()
