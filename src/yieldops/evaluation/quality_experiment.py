"""Run injected model adapters with durable reservations and sanitized telemetry.

No provider is constructed here. Callers must supply explicit authorization and
an adapter, and must persist the ledger across restarts.
"""

from collections.abc import Callable

from yieldops.common.schemas import InferenceResponse
from yieldops.evaluation.experiment_ledger import ExperimentLedger
from yieldops.evaluation.quality_prompt import parse_classification
from yieldops.evaluation.quality_routing import Outcome
from yieldops.telemetry.store import SQLiteTelemetryStore


def evaluate_attempt(
    *,
    experiment_id: str,
    item_id: str,
    model: str,
    labels: tuple[str, ...],
    ledger: ExperimentLedger,
    telemetry: SQLiteTelemetryStore,
    reservation_usd: float,
    cap_usd: float,
    max_attempts: int,
    infer: Callable[[], InferenceResponse],
    local: bool = False,
) -> Outcome:
    """Persist only label and telemetry. A crash after reservation blocks replay."""

    def call() -> dict:
        response = infer()
        t = response.telemetry
        if (
            t.experiment_id != experiment_id
            or response.model_name != model
            or t.model_name != model
        ):
            raise ValueError("provider identity or experiment mismatch")
        telemetry.add(t)
        if t.provenance != "measured" or t.token_count_provenance != "measured":
            raise ValueError("measured provider evidence required")
        if (
            not local and t.estimated_cost_usd is None
        ) or t.end_to_end_latency_ms is None:
            raise ValueError("missing cost or latency")
        if not local and t.estimated_cost_usd > reservation_usd:
            raise ValueError("estimated cost exceeds reservation")
        label = parse_classification(response.output, labels)
        return {
            "label": label if t.success else None,
            "latency_ms": t.end_to_end_latency_ms,
            "cloud_cost_usd": 0.0 if local else t.estimated_cost_usd,
            "input_tokens": t.input_tokens,
            "output_tokens": t.output_tokens,
            "ttft_ms": t.ttft_ms,
            "output_tokens_per_second": t.output_tokens_per_second,
            "failed": not t.success,
            "request_id": str(t.request_id),
        }

    result = ledger.run_once(
        experiment_id, item_id, model, reservation_usd, cap_usd, max_attempts, call
    )
    return Outcome(
        result["label"],
        result["latency_ms"],
        result["cloud_cost_usd"],
        result["failed"],
    )
