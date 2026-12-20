"""Enumerate compatible serving configurations for offline experiments."""

from __future__ import annotations

from itertools import product
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ServingGrid(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model_name: str = Field(min_length=1, max_length=128)
    quantizations: list[Literal["none", "awq", "gptq"]] = Field(
        min_length=1, max_length=3
    )
    supported_quantizations: list[Literal["none", "awq", "gptq"]] = Field(
        min_length=1, max_length=3
    )
    concurrency: list[int] = Field(min_length=1, max_length=16)
    max_batched_tokens: list[int] = Field(min_length=1, max_length=16)
    context_lengths: list[int] = Field(min_length=1, max_length=16)
    prefix_caching: list[bool] = Field(min_length=1, max_length=2)
    supported_prefix_caching: bool = False
    max_candidates: int = Field(default=100, ge=1, le=1000)

    @model_validator(mode="after")
    def validate_values(self) -> ServingGrid:
        if any(
            value < 1
            for values in (
                self.concurrency,
                self.max_batched_tokens,
                self.context_lengths,
            )
            for value in values
        ):
            raise ValueError("serving dimensions must be positive")
        return self


def enumerate_serving_candidates(grid: ServingGrid) -> dict[str, object]:
    """Generate configurations only when declared backend capabilities permit them."""
    candidates = []
    rejected = 0
    dimensions = product(
        sorted(set(grid.quantizations)),
        sorted(set(grid.concurrency)),
        sorted(set(grid.max_batched_tokens)),
        sorted(set(grid.context_lengths)),
        sorted(set(grid.prefix_caching)),
    )
    for quantization, concurrency, batch_tokens, context, caching in dimensions:
        if (
            quantization not in grid.supported_quantizations
            or (caching and not grid.supported_prefix_caching)
            or batch_tokens < concurrency
        ):
            rejected += 1
            continue
        if len(candidates) >= grid.max_candidates:
            raise ValueError("candidate count exceeds configured limit")
        candidates.append(
            {
                "candidate_id": f"serving-{len(candidates) + 1}",
                "model_name": grid.model_name,
                "quantization": quantization,
                "concurrency": concurrency,
                "max_num_batched_tokens": batch_tokens,
                "max_model_len": context,
                "enable_prefix_caching": caching,
            }
        )
    return {
        "candidates": candidates,
        "rejected_count": rejected,
        "capability_source": "caller-declared; verify against the serving engine and model",
        "execution_performed": False,
    }
