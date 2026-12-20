"""Read native vLLM Prometheus gauges without inventing missing signals."""

from __future__ import annotations

import json
import math
import re

_SAMPLE = re.compile(r"^([a-zA-Z_:][a-zA-Z0-9_:]*)(?:\{(.*)\})?\s+([^\s]+)(?:\s+\d+)?$")
_LABEL = re.compile(r'([a-zA-Z_][a-zA-Z0-9_]*)=("(?:[^"\\]|\\.)*")')
_GAUGES = {
    "vllm:num_requests_running": ("running_requests", None),
    "vllm:num_requests_waiting": ("waiting_requests", None),
    "vllm:kv_cache_usage_perc": ("kv_cache_fraction", 1),
}


def parse_vllm_metrics(text: str) -> dict[str, object]:
    """Preserve series labels and reject invalid or duplicate gauge samples."""
    series: dict[tuple[tuple[str, str], ...], dict[str, float]] = {}
    rejected = 0
    for line in text.splitlines():
        match = _SAMPLE.fullmatch(line.strip())
        if not match or match[1] not in _GAUGES:
            continue
        field, maximum = _GAUGES[match[1]]
        raw_labels = match[2] or ""
        labels = {}
        try:
            position = 0
            while position < len(raw_labels):
                label = _LABEL.match(raw_labels, position)
                if not label or label[1] in labels:
                    raise ValueError("invalid labels")
                labels[label[1]] = json.loads(label[2])
                position = label.end()
                if position < len(raw_labels):
                    if raw_labels[position] != ",":
                        raise ValueError("invalid label separator")
                    position += 1
                    if position == len(raw_labels):
                        raise ValueError("trailing label separator")
            value = float(match[3])
            if (
                not math.isfinite(value)
                or value < 0
                or (maximum is not None and value > maximum)
                or (maximum is None and not value.is_integer())
            ):
                raise ValueError("invalid gauge")
        except (ValueError, TypeError):
            rejected += 1
            continue
        values = series.setdefault(tuple(sorted(labels.items())), {})
        if field in values:
            raise ValueError("duplicate vLLM gauge for the same labels")
        values[field] = value
    return {
        "source": "vllm_prometheus",
        "provenance": "measured" if series else "unavailable",
        "series": [
            {"labels": dict(labels), "gauges": values}
            for labels, values in sorted(series.items())
        ],
        "rejected_samples": rejected,
    }
