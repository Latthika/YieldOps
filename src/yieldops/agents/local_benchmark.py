"""Opt-in, bounded classification benchmark against an operator-configured local server."""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter
from urllib.parse import urlsplit

import httpx
from pydantic import BaseModel, ConfigDict, Field

from yieldops.common.schemas import InferenceRequest, TaskCategory
from yieldops.evaluation.classification import classification_metrics, parse_label
from yieldops.inference.openai_compatible import (
    InferenceBackendError,
    OpenAICompatibleBackend,
)
from yieldops.workload.generator import nearest_rank

# Fixed, non-sensitive examples. These are smoke tests, not representative data.
EXAMPLES = (
    ("I cannot sign in after resetting my password.", "account_access"),
    ("My subscription was charged twice.", "billing"),
    ("Where can I find the product guide?", "general"),
    ("The desktop app crashes on startup.", "technical_support"),
)


class LocalBenchmarkRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    repetitions: int = Field(default=1, ge=1, le=3)
    concurrency: int = Field(default=1, ge=1, le=2)


def _local_configuration() -> tuple[str, str, str | None] | None:
    url = os.environ.get("YIELDOPS_BENCHMARK_BASE_URL", "").strip()
    model = os.environ.get("YIELDOPS_BENCHMARK_MODEL", "").strip()
    if not url and not model:
        return None
    parsed = urlsplit(url)
    # A literal loopback address avoids DNS and redirects to other hosts.
    if (
        parsed.scheme != "http"
        or parsed.hostname not in {"127.0.0.1", "::1"}
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path.rstrip("/") != "/v1"
        or parsed.query
        or parsed.fragment
        or not model
        or len(model) > 128
    ):
        raise ValueError("local benchmark configuration is invalid")
    return url.rstrip("/"), model, os.environ.get("YIELDOPS_BENCHMARK_API_KEY")


def run_local_benchmark(config: LocalBenchmarkRequest) -> dict[str, object]:
    """Run fixed synthetic examples; never accept a URL or prompt from the caller."""
    try:
        settings = _local_configuration()
    except ValueError:
        return {"status": "rejected", "reason": "invalid local benchmark configuration"}
    if settings is None:
        return {"status": "rejected", "reason": "local benchmark is not configured"}
    url, model, key = settings
    examples = EXAMPLES * config.repetitions
    with httpx.Client(timeout=15, trust_env=False, follow_redirects=False) as client:
        backend = OpenAICompatibleBackend(
            url, api_key=key, client=client, timeout_seconds=15
        )

        def invoke(example: tuple[str, str]) -> tuple[str | None, float | None]:
            prompt, _ = example
            request = InferenceRequest(
                prompt=(
                    "Classify the request. Reply with exactly one label from "
                    "account_access, billing, general, technical_support.\n" + prompt
                ),
                model_name=model,
                task_category=TaskCategory.CLASSIFICATION,
                temperature=0,
                max_output_tokens=16,
            )
            try:
                response = backend.infer(request)
            except InferenceBackendError:
                return None, None
            if response.model_name != model or not response.telemetry.success:
                return None, None
            return parse_label(
                response.output
            ), response.telemetry.end_to_end_latency_ms

        started = perf_counter()
        with ThreadPoolExecutor(max_workers=config.concurrency) as executor:
            rows = list(executor.map(invoke, examples))
        elapsed = perf_counter() - started
    latencies = [latency for _, latency in rows if latency is not None]
    metrics = classification_metrics(
        [label for _, label in examples], [label for label, _ in rows]
    )
    return {
        "status": "completed",
        "model": model,
        "dataset": "bundled classification smoke examples v1",
        "dataset_id": "classification-smoke-v1",
        "dataset_provenance": "synthetic",
        "concurrency": config.concurrency,
        "performance_provenance": "measured" if latencies else "unknown",
        "request_count": len(rows),
        "successful_requests": len(latencies),
        "failed_requests": len(rows) - len(latencies),
        "p95_latency_ms": nearest_rank(latencies, 0.95) if latencies else None,
        "requests_per_second": len(rows) / elapsed if elapsed > 0 else None,
        "quality": metrics,
        "execution_performed": False,
        "usable_for_production_recommendation": False,
    }
