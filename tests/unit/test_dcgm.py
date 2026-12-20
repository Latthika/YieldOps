import pytest

from yieldops.telemetry.dcgm import parse_dcgm_metrics


def test_reads_device_gauges_and_leaves_missing_fields_absent():
    result = parse_dcgm_metrics("""
# HELP DCGM_FI_DEV_GPU_UTIL GPU utilization
DCGM_FI_DEV_GPU_UTIL{UUID="GPU-a",gpu="0"} 72
DCGM_FI_DEV_FB_USED{UUID="GPU-a"} 100
DCGM_FI_DEV_FB_FREE{UUID="GPU-a"} 900
DCGM_FI_DEV_GPU_TEMP_CELSIUS{UUID="GPU-a"} 65
DCGM_FI_DEV_POWER_USAGE{UUID="GPU-b"} 125
DCGM_FI_DEV_GPU_UTIL{UUID="GPU-c"} 9223372036854775794
""")
    assert result["devices"]["GPU-a"]["memory_total_mib"] == 1000
    assert result["devices"]["GPU-a"]["utilization_percent"] == 72
    assert result["devices"]["GPU-b"] == {"power_watts": 125}
    assert "GPU-c" not in result["devices"]
    assert result["rejected_samples"] == 1


def test_conflicting_aliases_rejected():
    with pytest.raises(ValueError, match="conflicting"):
        parse_dcgm_metrics(
            'DCGM_FI_DEV_GPU_TEMP{gpu="0"} 60\nDCGM_FI_DEV_GPU_TEMP_CELSIUS{gpu="0"} 70'
        )
