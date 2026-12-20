"""Auditable token-price estimates; no provider billing or GPU costs implied."""

from collections import defaultdict
from collections.abc import Iterable
from datetime import timezone

from yieldops.common.schemas import (
    CostEstimate,
    CostRateCard,
    InferenceTelemetry,
    MetricProvenance,
)


def estimate_token_cost(
    records: Iterable[InferenceTelemetry], rate_card: CostRateCard
) -> CostEstimate:
    """Apply configured USD-per-1k-token rates to records with known counts."""
    by_model: dict[str, float] = defaultdict(float)
    by_category: dict[str, float] = defaultdict(float)
    by_tenant: dict[str, float] = defaultdict(float)
    total = 0.0
    priced = 0
    unpriced = 0
    successful_priced = 0
    token_provenance: dict[str, int] = defaultdict(int)
    first = last = None
    timestamp_complete = True

    for record in records:
        timestamp = record.timestamp_utc
        if timestamp.utcoffset() is not None:
            timestamp = timestamp.astimezone(timezone.utc)
            first = min(first, timestamp) if first else timestamp
            last = max(last, timestamp) if last else timestamp
        else:
            timestamp_complete = False
        rates = rate_card.rates_by_model.get(record.model_name)
        if rates is None or record.input_tokens is None or record.output_tokens is None:
            unpriced += 1
            continue
        cost = (
            record.input_tokens * rates.input_usd_per_1k_tokens
            + record.output_tokens * rates.output_usd_per_1k_tokens
        ) / 1_000
        total += cost
        priced += 1
        token_provenance[
            record.token_count_provenance.value
            if record.token_count_provenance
            else "unknown"
        ] += 1
        successful_priced += int(record.success)
        by_model[record.model_name] += cost
        by_category[record.task_category.value] += cost
        by_tenant[record.tenant_id or "unassigned"] += cost

    return CostEstimate(
        formula="(input_tokens / 1000 * input_rate) + (output_tokens / 1000 * output_rate)",
        priced_request_count=priced,
        unpriced_request_count=unpriced,
        total_estimated_cost_usd=round(total, 12),
        mean_estimated_cost_per_priced_request_usd=(
            round(total / priced, 12) if priced else None
        ),
        by_model_usd={key: round(value, 12) for key, value in sorted(by_model.items())},
        by_task_category_usd={
            key: round(value, 12) for key, value in sorted(by_category.items())
        },
        by_tenant_usd={
            key: round(value, 12) for key, value in sorted(by_tenant.items())
        },
        configured_rates_by_model=rate_card.rates_by_model,
        pricing_source=rate_card.pricing_source,
        measurement_start_utc=first if timestamp_complete else None,
        measurement_end_utc=last if timestamp_complete else None,
        priced_successful_request_count=successful_priced,
        estimated_cost_per_successful_request_usd=(
            round(total / successful_priced, 12) if successful_priced else None
        ),
        priced_token_provenance_counts=dict(sorted(token_provenance.items())),
        provenance=MetricProvenance.ESTIMATED,
    )
