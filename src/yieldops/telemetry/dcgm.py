"""Read supported NVIDIA DCGM exporter gauges without fabricating missing values."""

from __future__ import annotations

import json
import math
import re

_SAMPLE = re.compile(r"^([a-zA-Z_:][a-zA-Z0-9_:]*)(?:\{(.*)\})?\s+([^\s]+)(?:\s+\d+)?$")
_LABEL = re.compile(r'([a-zA-Z_][a-zA-Z0-9_]*)=("(?:[^"\\]|\\.)*")')
_FIELDS = {
    "DCGM_FI_DEV_GPU_UTIL": ("utilization_percent", 100),
    "DCGM_FI_DEV_FB_USED": ("memory_used_mib", 1e9),
    "DCGM_FI_DEV_FB_FREE": ("memory_free_mib", 1e9),
    "DCGM_FI_DEV_GPU_TEMP": ("temperature_celsius", 200),
    "DCGM_FI_DEV_GPU_TEMP_CELSIUS": ("temperature_celsius", 200),
    "DCGM_FI_DEV_POWER_USAGE": ("power_watts", 10000),
    "DCGM_FI_DEV_BOARD_POWER_WATTS": ("power_watts", 10000),
}


def parse_dcgm_metrics(text: str) -> dict[str, object]:
    """Extract per-device gauges, skipping unsupported and invalid values."""
    devices: dict[str, dict[str, float]] = {}
    rejected = 0
    for line in text.splitlines():
        match = _SAMPLE.fullmatch(line.strip())
        if not match or match[1] not in _FIELDS:
            continue
        field, maximum = _FIELDS[match[1]]
        labels = {}
        try:
            for label in _LABEL.finditer(match[2] or ""):
                labels[label[1]] = json.loads(label[2])
            value = float(match[3])
        except (ValueError, TypeError):
            rejected += 1
            continue
        device = labels.get("UUID") or labels.get("gpu")
        if not device or not math.isfinite(value) or not 0 <= value <= maximum:
            rejected += 1
            continue
        values = devices.setdefault(device, {})
        if field in values and values[field] != value:
            raise ValueError("conflicting DCGM values for the same device and field")
        values[field] = value
    for values in devices.values():
        if "memory_used_mib" in values and "memory_free_mib" in values:
            values["memory_total_mib"] = (
                values["memory_used_mib"] + values["memory_free_mib"]
            )
    return {
        "provenance": "measured",
        "source": "dcgm_exporter",
        "devices": devices,
        "rejected_samples": rejected,
    }
