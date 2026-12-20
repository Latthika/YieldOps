"""Compare task quality and timing on the same fixed examples."""

import asyncio
import time
from collections import defaultdict
from statistics import mean

import httpx

from yieldops.evaluation.task_metrics import (
    extraction_metrics,
    fenced_extraction_metrics,
    question_answer_metrics,
    summarization_metrics,
)
from yieldops.workload.generator import nearest_rank

SCORERS = {
    "structured_extraction": extraction_metrics,
    "summarization": summarization_metrics,
    "question_answering": question_answer_metrics,
}

PROMPT_FORMATS = ("direct", "task_instructions")


def format_prompt(item: dict, mode: str) -> str:
    """Apply a fixed instruction template without exposing reference answers."""
    if mode == "direct":
        return item["prompt"]
    if mode != "task_instructions":
        raise ValueError("unknown prompt format")
    instructions = {
        "structured_extraction": "Return only a valid JSON object with the requested fields. Do not use Markdown or explanations.",
        "summarization": "Return only a concise one-sentence summary. Do not add commentary.",
        "question_answering": "Return only the short answer. Do not include reasoning or extra text.",
    }
    return f"{instructions[item['task']]}\n\n{item['prompt']}"


def validate_examples(examples: list[dict]) -> None:
    ids = set()
    for item in examples:
        task = item.get("task")
        identifier = item.get("id")
        reference = item.get("reference")
        if (
            not isinstance(identifier, str)
            or not identifier
            or identifier in ids
            or not isinstance(task, str)
            or task not in SCORERS
            or not isinstance(item.get("prompt"), str)
            or not item["prompt"].strip()
            or not isinstance(
                reference, dict if task == "structured_extraction" else str
            )
            or not reference
        ):
            raise ValueError("invalid or duplicate task example")
        ids.add(identifier)
    if not ids:
        raise ValueError("dataset is empty")


async def run_task_trial(
    client: httpx.AsyncClient,
    examples: list[dict],
    model: str,
    concurrency: int,
    summary_lcs_min: float,
    prompt_format: str = "direct",
) -> dict:
    """Measure a bounded trial. Failed calls count against task success."""
    validate_examples(examples)
    if (
        not 1 <= concurrency <= 16
        or not 0 <= summary_lcs_min <= 1
        or prompt_format not in PROMPT_FORMATS
    ):
        raise ValueError("invalid trial settings")
    semaphore = asyncio.Semaphore(concurrency)

    async def invoke(item: dict) -> dict:
        async with semaphore:
            started = time.perf_counter()
            try:
                response = await client.post(
                    "/v1/inference",
                    json={
                        "prompt": format_prompt(item, prompt_format),
                        "model_name": model,
                        "task_category": item["task"],
                        "temperature": 0,
                        "top_p": 1,
                        "max_output_tokens": 128,
                    },
                )
                response.raise_for_status()
                payload = response.json()
                if (
                    payload["model_name"] != model
                    or payload["telemetry"]["provenance"] != "measured"
                    or payload["telemetry"]["success"] is not True
                    or not isinstance(payload["output"], str)
                ):
                    raise ValueError("unverified backend response")
                metrics = SCORERS[item["task"]](item["reference"], payload["output"])
                if item["task"] == "structured_extraction":
                    recovered = fenced_extraction_metrics(
                        item["reference"], payload["output"]
                    )
                    metrics["fence_tolerant_field_f1"] = recovered["field_f1"]
                    metrics["fence_tolerant_exact_fields"] = recovered["exact_fields"]
                if item["task"] == "structured_extraction":
                    correct = metrics["exact_fields"] == 1
                elif item["task"] == "summarization":
                    correct = metrics["lcs_f1"] >= summary_lcs_min
                else:
                    correct = metrics["exact_match"] == 1
                return {
                    "task": item["task"],
                    "latency_ms": (time.perf_counter() - started) * 1000,
                    "metrics": metrics,
                    "correct": correct,
                }
            except (httpx.HTTPError, KeyError, ValueError, TypeError):
                return {
                    "task": item["task"],
                    "latency_ms": (time.perf_counter() - started) * 1000,
                    "metrics": None,
                    "correct": False,
                }

    started = time.perf_counter()
    rows = await asyncio.gather(*(invoke(item) for item in examples))
    elapsed = time.perf_counter() - started
    groups = defaultdict(list)
    for row in rows:
        groups[row["task"]].append(row)
    return {
        "concurrency": concurrency,
        "requests": len(rows),
        "successful_requests": sum(row["metrics"] is not None for row in rows),
        "correct_tasks": sum(row["correct"] for row in rows),
        "elapsed_seconds": elapsed,
        "requests_per_second": len(rows) / elapsed,
        "client_p95_ms": nearest_rank([row["latency_ms"] for row in rows], 0.95),
        "tasks": {
            task: {
                "count": len(items),
                "correct": sum(item["correct"] for item in items),
                "failed": sum(item["metrics"] is None for item in items),
                "mean_metrics_on_success": {
                    key: mean(
                        item["metrics"][key]
                        for item in items
                        if item["metrics"] is not None
                    )
                    for key in next(
                        (
                            item["metrics"]
                            for item in items
                            if item["metrics"] is not None
                        ),
                        {},
                    )
                },
            }
            for task, items in sorted(groups.items())
        },
    }
