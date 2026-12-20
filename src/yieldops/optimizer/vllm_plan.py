"""Translate serving candidates into reviewable vLLM argument vectors."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class VllmCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    candidate_id: str = Field(min_length=1, max_length=100)
    model_name: str = Field(
        min_length=1, max_length=128, pattern=r"^[A-Za-z0-9][A-Za-z0-9_./-]*$"
    )
    quantization: Literal["none", "awq", "gptq"]
    concurrency: int = Field(ge=1, le=1024)
    max_num_batched_tokens: int = Field(ge=1)
    max_model_len: int = Field(ge=1)
    enable_prefix_caching: bool


class VllmPlanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    candidate: VllmCandidate
    max_num_seqs: int = Field(ge=1, le=1024)
    supported_quantizations: list[Literal["none", "awq", "gptq"]] = Field(min_length=1)
    supports_prefix_caching: bool
    model_revision: str = Field(pattern=r"^[a-f0-9]{40}$")


def plan_vllm_candidate(request: VllmPlanRequest) -> dict[str, object]:
    """Return arguments for manual review. No process or infrastructure is started."""
    candidate = request.candidate
    if candidate.quantization not in request.supported_quantizations:
        raise ValueError("quantization is not declared supported")
    if candidate.enable_prefix_caching and not request.supports_prefix_caching:
        raise ValueError("prefix caching is not declared supported")
    if candidate.max_num_batched_tokens < request.max_num_seqs:
        raise ValueError("batched token budget must cover max_num_seqs")
    argv = [
        "vllm",
        "serve",
        candidate.model_name,
        "--revision",
        request.model_revision,
        "--max-num-seqs",
        str(request.max_num_seqs),
        "--max-num-batched-tokens",
        str(candidate.max_num_batched_tokens),
        "--max-model-len",
        str(candidate.max_model_len),
        "--enable-prefix-caching"
        if candidate.enable_prefix_caching
        else "--disable-prefix-caching",
    ]
    if candidate.quantization != "none":
        argv.extend(["--quantization", candidate.quantization])
    return {
        "candidate_id": candidate.candidate_id,
        "server_argv": argv,
        "client_concurrency": candidate.concurrency,
        "execution_performed": False,
        "capability_source": "operator declaration; verify model, hardware and vLLM version",
        "notes": [
            "Client concurrency and scheduler sequence limits are independent.",
            "The none quantization setting leaves vLLM model-config detection enabled.",
            "Verify model revision, memory capacity and effective server settings before benchmarking.",
        ],
    }
