"""Compare local inference throughput and tail latency across concurrency limits."""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
from collections.abc import Callable
from pathlib import Path

import httpx

from yieldops.workload.generator import run_workload

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "experiments/configs/milestone_4_concurrency.json"
DEFAULT_JSON = ROOT / "experiments/results/milestone_4_concurrency.json"
DEFAULT_MARKDOWN = ROOT / "experiments/results/milestone_4_concurrency.md"


async def run_experiment(
    base_url: str,
    *,
    model_name: str,
    requests_per_trial: int,
    concurrency_limits: tuple[int, ...],
    repetitions: int,
    pattern: str,
    seed: int,
    max_output_tokens: int,
    temperature: float,
    top_p: float,
    transport_factory: Callable[[], httpx.AsyncBaseTransport] | None = None,
) -> dict[str, object]:
    """Run identical seeded workloads at each concurrency limit."""
    if requests_per_trial < 1 or repetitions < 1 or not concurrency_limits:
        raise ValueError(
            "requests, repetitions, and concurrency limits must be positive"
        )
    if any(limit < 1 for limit in concurrency_limits):
        raise ValueError("concurrency limits must be positive")

    trials = []
    for concurrency in concurrency_limits:
        for repetition in range(1, repetitions + 1):
            report = await run_workload(
                base_url,
                requests_per_trial,
                concurrency,
                pattern=pattern,
                seed=seed,
                model_name=model_name,
                max_output_tokens=max_output_tokens,
                temperature=temperature,
                top_p=top_p,
                transport=transport_factory() if transport_factory else None,
            )
            trials.append(
                {
                    "concurrency_limit": concurrency,
                    "repetition": repetition,
                    "workload": report,
                }
            )

    summaries = []
    for concurrency in concurrency_limits:
        group = [
            trial["workload"]
            for trial in trials
            if trial["concurrency_limit"] == concurrency
        ]
        summaries.append(
            {
                "concurrency_limit": concurrency,
                "trial_count": len(group),
                "median_requests_per_second": _median(
                    [float(item["requests_per_second"]) for item in group]
                ),
                "median_client_p50_ms": _median(
                    [float(item["client_http_latency_ms"]["p50"]) for item in group]
                ),
                "median_client_p95_ms": _median(
                    [float(item["client_http_latency_ms"]["p95"]) for item in group]
                ),
                "median_ttft_p50_ms": _median(
                    [
                        float(item["server_inference_metrics"]["ttft_ms"]["p50"])
                        for item in group
                    ]
                ),
                "median_ttft_p95_ms": _median(
                    [
                        float(item["server_inference_metrics"]["ttft_ms"]["p95"])
                        for item in group
                    ]
                ),
                "median_tpot_p50_ms": _median(
                    [
                        float(item["server_inference_metrics"]["tpot_ms"]["p50"])
                        for item in group
                    ]
                ),
                "median_end_to_end_p50_ms": _median(
                    [
                        float(
                            item["server_inference_metrics"]["end_to_end_latency_ms"][
                                "p50"
                            ]
                        )
                        for item in group
                    ]
                ),
                "median_end_to_end_p95_ms": _median(
                    [
                        float(
                            item["server_inference_metrics"]["end_to_end_latency_ms"][
                                "p95"
                            ]
                        )
                        for item in group
                    ]
                ),
                "successful_requests": sum(
                    int(item["successful_http_requests"]) for item in group
                ),
                "requested_requests": sum(int(item["requested"]) for item in group),
            }
        )

    return {
        "experiment": "local model concurrency comparison",
        "configuration": {
            "model_name": model_name,
            "requests_per_trial": requests_per_trial,
            "concurrency_limits": list(concurrency_limits),
            "repetitions": repetitions,
            "pattern": pattern,
            "seed": seed,
            "max_output_tokens": max_output_tokens,
            "temperature": temperature,
            "top_p": top_p,
        },
        "trials": trials,
        "summary": summaries,
        "limits": [
            "Workload prompts are synthetic and do not measure task quality.",
            "This is one local Apple Silicon model/server configuration, not CUDA or production capacity evidence.",
            "Summary values are medians of each trial's percentile/throughput values.",
        ],
    }


def _median(values: list[float]) -> float:
    return statistics.median(values)


def write_report(path: Path, result: dict[str, object]) -> None:
    lines = [
        "# Local Model Concurrency Experiment",
        "",
        "Generated by `scripts/run_concurrency_experiment.py`; full precision is in the JSON beside this report.",
        "Each row reports the median of repeated per-trial measurements.",
        "",
        "| Concurrency | Requests/s | Client P50/P95 ms | TTFT P50/P95 ms | TPOT P50 ms | Backend E2E P50/P95 ms | Successes |",
        "|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for item in result["summary"]:
        lines.append(
            f"| {item['concurrency_limit']} | {item['median_requests_per_second']:.3f} | "
            f"{item['median_client_p50_ms']:.2f}/{item['median_client_p95_ms']:.2f} | "
            f"{item['median_ttft_p50_ms']:.2f}/{item['median_ttft_p95_ms']:.2f} | "
            f"{item['median_tpot_p50_ms']:.2f} | "
            f"{item['median_end_to_end_p50_ms']:.2f}/{item['median_end_to_end_p95_ms']:.2f} | "
            f"{item['successful_requests']}/{item['requested_requests']} |"
        )
    lines += ["", "## Limits", ""]
    lines.extend(f"- {limit}" for limit in result["limits"])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--json-output", type=Path, default=DEFAULT_JSON)
    parser.add_argument("--markdown-output", type=Path, default=DEFAULT_MARKDOWN)
    args = parser.parse_args()
    config = json.loads(args.config.read_text())
    result = asyncio.run(
        run_experiment(
            args.base_url,
            model_name=config["model_name"],
            requests_per_trial=config["requests_per_trial"],
            concurrency_limits=tuple(config["concurrency_limits"]),
            repetitions=config["repetitions"],
            pattern=config["pattern"],
            seed=config["seed"],
            max_output_tokens=config["max_output_tokens"],
            temperature=config["temperature"],
            top_p=config["top_p"],
        )
    )
    result["host"] = config["host"]
    result["runtime_versions"] = config["runtime_versions"]
    args.json_output.parent.mkdir(parents=True, exist_ok=True)
    args.json_output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    write_report(args.markdown_output, result)
    print(json.dumps(result["summary"], indent=2))


if __name__ == "__main__":
    main()
