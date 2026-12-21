"""Validate the fixed synthetic Claude benchmark with a persistent budget."""

import argparse
import json
import os
from pathlib import Path

import httpx

from scripts.benchmark_budget import BenchmarkBudget, BudgetExceeded
from scripts.synthetic_capture import capture_synthetic
from yieldops.common.schemas import InferenceRequest, InferenceResponse
from yieldops.inference.anthropic import PRICES, AnthropicBackend
from yieldops.inference.errors import InferenceBackendError
from yieldops.inference.structured import BenchmarkStatus, validate_status
from yieldops.telemetry.prometheus import PrometheusMetrics
from yieldops.telemetry.store import SQLiteTelemetryStore

MODEL = "claude-haiku-4-5-20251001"
CAP_USD = 0.05
ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / ".cloud-smoke"
EXPERIMENT = "v02-cloud-benchmark"
PROMPT = 'Return only JSON with one key "status" and value "ready".'


def run_one(
    backend, store, metrics, *, stream: bool, capture: Path | None = None
) -> dict:
    request = InferenceRequest(
        prompt=PROMPT,
        model_name=backend.model,
        max_output_tokens=32,
        stream=stream,
        experiment_id=EXPERIMENT,
    )
    try:
        previous_metrics = metrics.render()
        chunks = []
        response = None
        for item in backend.generate(
            request, stream=stream, output_schema=BenchmarkStatus.model_json_schema()
        ):
            if isinstance(item, InferenceResponse):
                response = item
            else:
                chunks.append(item)
        if response is None:
            return {
                "stream": stream,
                "validated": False,
                "error": "missing_final_response",
            }
        t = response.telemetry
        diagnostics = validate_status(
            response.output, t.stop_reason, t.content_block_types
        )
        if capture is not None:
            capture_synthetic(capture, str(t.request_id), response.output)
        store.add(t)
        metrics.record(t)
        persisted = any(
            r.request_id == t.request_id and r.experiment_id == EXPERIMENT
            for r in store.snapshot()
        )
        rendered = metrics.render()

        def metric_value(name: str, labels: str) -> float | None:
            prefix = name + "{" + labels + "} "
            values = [
                line[len(prefix) :]
                for line in rendered.splitlines()
                if line.startswith(prefix)
            ]
            try:
                return float(values[0]) if len(values) == 1 else None
            except ValueError:
                return None

        # Compare counter deltas for this request, even when the registry already has data.
        import math

        before = previous_metrics
        expected = {
            "requests": (
                "yieldops_inference_requests_total",
                'provenance="measured",outcome="success"',
                1,
            ),
            "input_tokens": (
                "yieldops_inference_tokens_total",
                'provenance="measured",direction="input"',
                t.input_tokens,
            ),
            "output_tokens": (
                "yieldops_inference_tokens_total",
                'provenance="measured",direction="output"',
                t.output_tokens,
            ),
            "estimated_cost_usd": (
                "yieldops_inference_estimated_cost_usd_total",
                'timing_provenance="measured"',
                t.estimated_cost_usd,
            ),
        }
        metric_checks = {}
        for key, (name, labels, value) in expected.items():
            current = metric_value(name, labels)
            prior = next(
                (
                    float(line.split()[-1])
                    for line in before.splitlines()
                    if line.startswith(name + "{" + labels + "} ")
                ),
                0.0,
            )
            metric_checks[key] = (
                current is not None
                and value is not None
                and math.isclose(current - prior, value, rel_tol=1e-8, abs_tol=1e-12)
            )
        latency_count = metric_value(
            "yieldops_inference_latency_seconds_count", 'provenance="measured"'
        )
        latency_sum = metric_value(
            "yieldops_inference_latency_seconds_sum", 'provenance="measured"'
        )

        def prior_value(name: str) -> float:
            prefix = name + '{provenance="measured"} '
            return next(
                (
                    float(line[len(prefix) :])
                    for line in before.splitlines()
                    if line.startswith(prefix)
                ),
                0.0,
            )

        metric_checks["latency_count"] = latency_count is not None and math.isclose(
            latency_count - prior_value("yieldops_inference_latency_seconds_count"), 1
        )
        metric_checks["latency_sum"] = (
            latency_sum is not None
            and t.end_to_end_latency_ms is not None
            and math.isclose(
                latency_sum - prior_value("yieldops_inference_latency_seconds_sum"),
                t.end_to_end_latency_ms / 1000,
                rel_tol=1e-5,
                abs_tol=1e-8,
            )
        )
        price = PRICES[backend.model]
        cost_ok = (
            t.input_tokens is not None
            and t.output_tokens is not None
            and t.estimated_cost_usd is not None
            and math.isclose(
                t.estimated_cost_usd,
                (
                    t.input_tokens * price.input_per_million
                    + t.output_tokens * price.output_per_million
                )
                / 1_000_000,
                rel_tol=1e-12,
            )
        )
        checks = {
            "structured_json": diagnostics["category"] == "valid",
            "stream_assembly": bool(chunks) and "".join(chunks) == response.output
            if stream
            else None,
            "ttft": t.ttft_ms is not None and 0 <= t.ttft_ms <= t.end_to_end_latency_ms
            if stream and t.end_to_end_latency_ms is not None
            else None,
            "latency": t.end_to_end_latency_ms is not None
            and t.end_to_end_latency_ms >= 0,
            "provider_usage": t.token_count_provenance == "measured"
            and t.input_tokens is not None
            and t.output_tokens is not None,
            "cost": cost_ok,
            "provider": t.provider == "anthropic" and t.provenance == "measured",
            "persistence": persisted,
            "prometheus": all(metric_checks.values()),
        }
        return {
            "stream": stream,
            "validated": all(v for v in checks.values() if v is not None),
            "checks": checks,
            "diagnostics": diagnostics,
            "prometheus_checks": metric_checks,
            "telemetry": t.model_dump(mode="json"),
        }
    except InferenceBackendError as exc:
        store.add(exc.telemetry)
        metrics.record(exc.telemetry)
        return {
            "stream": stream,
            "validated": False,
            "error": exc.telemetry.error_type,
            "telemetry": exc.telemetry.model_dump(mode="json"),
        }
    except BudgetExceeded:
        return {
            "stream": stream,
            "validated": False,
            "error": "approved_budget_exhausted",
        }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--approve-paid-calls", action="store_true")
    parser.add_argument(
        "--resume-stream",
        action="store_true",
        help="Use the one remaining approved attempt for streaming JSON",
    )
    parser.add_argument(
        "--capture-synthetic",
        action="store_true",
        help="Save only this fixed synthetic response in a private directory",
    )
    args = parser.parse_args()
    if not args.approve_paid_calls or not args.resume_stream:
        parser.error(
            "explicit approval and --resume-stream are required for the remaining request"
        )
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not key:
        parser.error("ANTHROPIC_API_KEY is unavailable; no request sent")
    if not (STATE / "budget.sqlite3").is_file():
        parser.error("existing budget ledger required")
    budget = BenchmarkBudget(STATE / "budget.sqlite3", MODEL, CAP_USD)
    if budget.snapshot()["attempts"] != 1:
        parser.error("exactly one prior attempt required")
    price = PRICES[MODEL]

    def reserve_request(request: httpx.Request) -> None:
        body = json.loads(request.content)
        prompt = body["messages"][0]["content"]
        ceiling = (
            (
                len(prompt.encode())
                + len(json.dumps(body.get("output_config", {})).encode())
                + 1024
            )
            * price.input_per_million
            + body["max_tokens"] * price.output_per_million
        ) / 1_000_000
        budget.reserve(ceiling, max_attempts=2, expected_attempts=1)

    store = SQLiteTelemetryStore(STATE / "telemetry.sqlite3")
    try:
        with httpx.Client(
            timeout=30,
            trust_env=False,
            follow_redirects=False,
            event_hooks={"request": [reserve_request]},
        ) as client:
            backend = AnthropicBackend(
                key, MODEL, CAP_USD, max_retries=0, client=client
            )
            result = run_one(
                backend,
                store,
                PrometheusMetrics(),
                stream=True,
                capture=STATE / "synthetic-debug" if args.capture_synthetic else None,
            )
        print(json.dumps({"result": result, "ledger": budget.snapshot()}, indent=2))
        if not result["validated"]:
            raise SystemExit(1)
    finally:
        store.close()


if __name__ == "__main__":
    main()
