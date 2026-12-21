"""Low-cardinality Prometheus text exposition for process-local metrics."""

from collections import defaultdict
from threading import Lock

from yieldops.common.schemas import InferenceTelemetry


class PrometheusMetrics:
    """Track request totals and histogram observations without a runtime package."""

    def __init__(self) -> None:
        self._requests: dict[tuple[str, str], int] = defaultdict(int)
        self._latency_buckets: dict[str, list[int]] = defaultdict(lambda: [0] * 11)
        self._latency_sums: dict[str, float] = defaultdict(float)
        self._latency_counts: dict[str, int] = defaultdict(int)
        self._token_counts: dict[tuple[str, str], int] = defaultdict(int)
        self._estimated_cost: dict[str, float] = defaultdict(float)
        self._lock = Lock()

    def record(self, telemetry: InferenceTelemetry) -> None:
        provenance = telemetry.provenance.value
        outcome = "success" if telemetry.success else "failure"
        with self._lock:
            self._requests[(provenance, outcome)] += 1
            for direction, count in (
                ("input", telemetry.input_tokens),
                ("output", telemetry.output_tokens),
            ):
                if count is not None and telemetry.token_count_provenance is not None:
                    self._token_counts[
                        (telemetry.token_count_provenance.value, direction)
                    ] += count
            if telemetry.estimated_cost_usd is not None:
                self._estimated_cost[provenance] += telemetry.estimated_cost_usd
            if telemetry.end_to_end_latency_ms is not None:
                seconds = telemetry.end_to_end_latency_ms / 1_000
                buckets = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10)
                for index, bound in enumerate(buckets):
                    if seconds <= bound:
                        self._latency_buckets[provenance][index] += 1
                self._latency_sums[provenance] += seconds
                self._latency_counts[provenance] += 1

    def render(self) -> str:
        """Render the Prometheus 0.0.4 text format, including histogram buckets."""
        with self._lock:
            requests = dict(self._requests)
            latency_buckets = {
                key: tuple(values) for key, values in self._latency_buckets.items()
            }
            latency_sums = dict(self._latency_sums)
            latency_counts = dict(self._latency_counts)
            token_counts = dict(self._token_counts)
            costs = dict(self._estimated_cost)

        lines = [
            "# HELP yieldops_inference_requests_total Inference requests handled by this API process.",
            "# TYPE yieldops_inference_requests_total counter",
        ]
        for (provenance, outcome), count in sorted(requests.items()):
            lines.append(
                f'yieldops_inference_requests_total{{provenance="{provenance}",outcome="{outcome}"}} {count}'
            )

        lines += [
            "# HELP yieldops_inference_latency_seconds Backend-reported end-to-end inference latency in seconds.",
            "# TYPE yieldops_inference_latency_seconds histogram",
        ]
        bucket_bounds = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10)
        for provenance, counts in sorted(latency_buckets.items()):
            for bound, count in zip(bucket_bounds, counts):
                lines.append(
                    f'yieldops_inference_latency_seconds_bucket{{provenance="{provenance}",le="{bound:g}"}} {count}'
                )
            lines.append(
                f'yieldops_inference_latency_seconds_bucket{{provenance="{provenance}",le="+Inf"}} {latency_counts[provenance]}'
            )
            lines.append(
                f'yieldops_inference_latency_seconds_sum{{provenance="{provenance}"}} {latency_sums[provenance]:g}'
            )
            lines.append(
                f'yieldops_inference_latency_seconds_count{{provenance="{provenance}"}} {latency_counts[provenance]}'
            )
        lines += [
            "# HELP yieldops_inference_tokens_total Reported or simulated token counts.",
            "# TYPE yieldops_inference_tokens_total counter",
        ]
        for (provenance, direction), count in sorted(token_counts.items()):
            lines.append(
                f'yieldops_inference_tokens_total{{provenance="{provenance}",direction="{direction}"}} {count}'
            )
        lines += [
            "# HELP yieldops_inference_estimated_cost_usd_total Estimated cost, not billing.",
            "# TYPE yieldops_inference_estimated_cost_usd_total counter",
        ]
        for provenance, cost in sorted(costs.items()):
            lines.append(
                f'yieldops_inference_estimated_cost_usd_total{{timing_provenance="{provenance}"}} {cost:.12g}'
            )
        return "\n".join(lines) + "\n"
