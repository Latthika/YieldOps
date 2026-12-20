import pytest

from yieldops.optimizer.serving_grid import ServingGrid, enumerate_serving_candidates


def grid(**changes):
    return ServingGrid.model_validate(
        {
            "model_name": "fixture",
            "quantizations": ["none", "awq"],
            "supported_quantizations": ["none"],
            "concurrency": [1, 4],
            "max_batched_tokens": [2],
            "context_lengths": [128],
            "prefix_caching": [False, True],
        }
        | changes
    )


def test_grid_filters_unsupported_and_inconsistent_settings():
    result = enumerate_serving_candidates(grid())
    assert len(result["candidates"]) == 1
    assert result["rejected_count"] == 7
    assert result["execution_performed"] is False


def test_grid_rejects_excess_candidates():
    with pytest.raises(ValueError, match="exceeds"):
        enumerate_serving_candidates(
            grid(supported_quantizations=["none", "awq"], max_candidates=1)
        )
