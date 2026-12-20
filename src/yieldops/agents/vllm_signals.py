"""Map a selected native vLLM series into diagnostic observations."""

from yieldops.agents.schemas import InfrastructureObservation, InfrastructureSignals


def vllm_infrastructure_signals(
    parsed: dict, *, labels: dict[str, str], provenance: str
) -> InfrastructureSignals:
    """Require an exact label match and explicit source provenance."""
    if provenance not in {"measured", "simulated"}:
        raise ValueError("provenance must be measured or simulated")
    matches = [row for row in parsed["series"] if row["labels"] == labels]
    if len(matches) != 1:
        raise ValueError("select exactly one vLLM series by its full labels")
    values = matches[0]["gauges"]

    def observation(field: str, unit: str, factor: float = 1):
        if field not in values:
            return None
        return InfrastructureObservation(
            value=values[field] * factor,
            unit=unit,
            provenance=provenance,
            source="vllm_prometheus",
        )

    return InfrastructureSignals(
        active_requests=observation("running_requests", "requests"),
        queue_depth=observation("waiting_requests", "requests"),
        kv_cache_utilization=observation("kv_cache_fraction", "percent", 100),
    )
