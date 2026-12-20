"""Measure latency and classification quality on the same fixed requests."""

import argparse
import asyncio
import json
import os
import platform
import time
from pathlib import Path

import httpx

from scripts.evaluate_model_quality import DEFAULT_DATASET, load_examples
from yieldops.evaluation.classification import classification_metrics, parse_label
from yieldops.workload.generator import nearest_rank


async def run_sweep(
    client: httpx.AsyncClient,
    examples: list[dict[str, str]],
    model: str,
    concurrency: int,
    repetitions: int,
) -> dict:
    if not examples or not 1 <= concurrency <= 16 or not 1 <= repetitions <= 10:
        raise ValueError("invalid sweep dimensions")
    trials = []
    for repetition in range(repetitions):
        semaphore = asyncio.Semaphore(concurrency)

        async def invoke(item):
            prompt = (
                "Classify the support request into exactly one category. "
                "Return exactly one label: billing, technical_support, account_access, or general.\n"
                f"Request: {item['prompt']}"
            )
            async with semaphore:
                started = time.perf_counter()
                try:
                    response = await client.post(
                        "/v1/inference",
                        json={
                            "prompt": prompt,
                            "model_name": model,
                            "task_category": "classification",
                            "max_output_tokens": 32,
                            "temperature": 0,
                            "top_p": 1,
                        },
                    )
                    response.raise_for_status()
                    payload = response.json()
                    telemetry = payload["telemetry"]
                    if (
                        payload["model_name"] != model
                        or telemetry["provenance"] != "measured"
                        or telemetry["token_count_provenance"] != "measured"
                        or not telemetry["success"]
                    ):
                        raise ValueError("unverified backend evidence")
                    return (
                        parse_label(payload["output"]),
                        (time.perf_counter() - started) * 1000,
                        telemetry,
                    )
                except (httpx.HTTPError, KeyError, ValueError):
                    return None, (time.perf_counter() - started) * 1000, None

        started = time.perf_counter()
        results = await asyncio.gather(*(invoke(item) for item in examples))
        elapsed = time.perf_counter() - started
        successful = [row for row in results if row[2] is not None]
        trials.append(
            {
                "repetition": repetition + 1,
                "requests": len(results),
                "successful": len(successful),
                "elapsed_seconds": elapsed,
                "requests_per_second": len(successful) / elapsed,
                "client_p95_ms": nearest_rank([row[1] for row in results], 0.95),
                "ttft_p95_ms": nearest_rank(
                    [
                        row[2]["ttft_ms"]
                        for row in successful
                        if row[2]["ttft_ms"] is not None
                    ],
                    0.95,
                )
                if any(row[2]["ttft_ms"] is not None for row in successful)
                else None,
                "tpot_p95_ms": nearest_rank(
                    [
                        row[2]["tpot_ms"]
                        for row in successful
                        if row[2]["tpot_ms"] is not None
                    ],
                    0.95,
                )
                if any(row[2]["tpot_ms"] is not None for row in successful)
                else None,
                "quality": classification_metrics(
                    [item["label"] for item in examples], [row[0] for row in results]
                ),
            }
        )
    return {
        "model": model,
        "performance_provenance": "measured",
        "quality_metric_provenance": "measured",
        "host": f"{platform.system()} {platform.machine()}",
        "dataset_provenance": "synthetic",
        "configuration": {
            "concurrency": concurrency,
            "repetitions": repetitions,
            "temperature": 0,
            "top_p": 1,
            "max_output_tokens": 32,
        },
        "trials": trials,
        "limits": [
            "Fixed synthetic labels do not establish representative quality.",
            "Client latency excludes time waiting for the client semaphore.",
            "No cost or GPU measurements are collected.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--model-revision", help="Verified deployed model revision")
    parser.add_argument("--concurrency", type=int, required=True)
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output already exists")
    token = os.environ.get("YIELDOPS_CLIENT_API_KEY", "")

    async def execute():
        async with httpx.AsyncClient(
            base_url=args.base_url,
            timeout=120,
            headers={"Authorization": f"Bearer {token}"} if token else {},
        ) as client:
            return await run_sweep(
                client,
                load_examples(DEFAULT_DATASET),
                args.model,
                args.concurrency,
                args.repetitions,
            )

    result = asyncio.run(execute())
    result["model_revision"] = args.model_revision
    result["dataset"] = DEFAULT_DATASET.relative_to(
        Path(__file__).resolve().parents[1]
    ).as_posix()
    with args.output.open("x") as output:
        output.write(json.dumps(result, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
