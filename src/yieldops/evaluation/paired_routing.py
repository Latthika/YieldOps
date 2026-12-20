"""Collect paired inference outcomes for offline routing studies."""

from __future__ import annotations

import time

import httpx

from yieldops.evaluation.classification import parse_label


async def collect_paired_outcomes(
    client: httpx.AsyncClient,
    examples: list[dict[str, str]],
    difficulty: dict[str, float],
    models: tuple[str, str],
    *,
    max_output_tokens: int = 12,
    model_clients: dict[str, httpx.AsyncClient] | None = None,
) -> list[dict]:
    """Measure both models per task, failing closed on incomplete evidence."""
    if len(set(models)) != 2 or not examples:
        raise ValueError("two distinct models and at least one task are required")
    if model_clients is not None and set(model_clients) != set(models):
        raise ValueError("model clients must cover exactly both models")
    if not 1 <= max_output_tokens <= 2048:
        raise ValueError("invalid output token limit")
    ids = [item["id"] for item in examples]
    if len(set(ids)) != len(ids) or set(ids) != set(difficulty):
        raise ValueError("difficulty must cover exactly the unique example IDs")
    if any(not 0 <= value <= 1 for value in difficulty.values()):
        raise ValueError("difficulty must be between zero and one")
    tasks = []
    for item in examples:
        outcomes = {}
        prompt = (
            "Classify the support request into exactly one category. "
            "Return exactly one label: billing, technical_support, account_access, or general.\n"
            f"Request: {item['prompt']}"
        )
        for model in models:
            start = time.perf_counter()
            target = model_clients[model] if model_clients is not None else client
            response = await target.post(
                "/v1/inference",
                json={
                    "prompt": prompt,
                    "model_name": model,
                    "task_category": "classification",
                    "max_output_tokens": max_output_tokens,
                    "temperature": 0,
                    "top_p": 1,
                },
            )
            elapsed = (time.perf_counter() - start) * 1000
            response.raise_for_status()
            payload = response.json()
            telemetry = payload["telemetry"]
            if (
                payload["model_name"] != model
                or telemetry.get("provenance") != "measured"
                or telemetry.get("token_count_provenance") != "measured"
                or not telemetry.get("success")
                or telemetry.get("input_tokens") is None
                or telemetry.get("output_tokens") is None
            ):
                raise ValueError(
                    "paired study requires measured model and token evidence"
                )
            outcomes[model] = {
                "input_tokens": telemetry["input_tokens"],
                "output_tokens": telemetry["output_tokens"],
                "correct": parse_label(payload["output"]) == item["label"],
                "latency_ms": max(elapsed, 0.000001),
            }
        tasks.append(
            {
                "task_id": item["id"],
                "difficulty": difficulty[item["id"]],
                "outcomes": outcomes,
            }
        )
    return tasks
