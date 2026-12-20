import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from yieldops.optimizer.vllm_plan import VllmPlanRequest, plan_vllm_candidate

EXAMPLE = (
    Path(__file__).resolve().parents[2] / "experiments/configs/vllm_candidate_plan.json"
)


def request_data():
    return json.loads(EXAMPLE.read_text())


def test_plan_separates_client_concurrency_from_scheduler():
    result = plan_vllm_candidate(VllmPlanRequest.model_validate(request_data()))
    argv = result["server_argv"]
    assert argv[:3] == ["vllm", "serve", "example/model"]
    assert argv[argv.index("--max-num-seqs") + 1] == "8"
    assert "--disable-prefix-caching" in argv
    assert "--quantization" not in argv
    assert result["client_concurrency"] == 4
    assert result["execution_performed"] is False


def test_plan_checks_capabilities_and_token_budget():
    data = request_data()
    data["candidate"]["quantization"] = "awq"
    with pytest.raises(ValueError, match="quantization"):
        plan_vllm_candidate(VllmPlanRequest.model_validate(data))
    data["supported_quantizations"].append("awq")
    data["candidate"]["enable_prefix_caching"] = True
    with pytest.raises(ValueError, match="prefix"):
        plan_vllm_candidate(VllmPlanRequest.model_validate(data))
    data["supports_prefix_caching"] = True
    data["candidate"]["max_num_batched_tokens"] = 2
    with pytest.raises(ValueError, match="token budget"):
        plan_vllm_candidate(VllmPlanRequest.model_validate(data))
    data["candidate"]["max_num_batched_tokens"] = 16
    argv = plan_vllm_candidate(VllmPlanRequest.model_validate(data))["server_argv"]
    assert argv[-2:] == ["--quantization", "awq"]
    assert "--enable-prefix-caching" in argv


def test_plan_rejects_unpinned_revision_and_option_injection():
    data = request_data()
    data["model_revision"] = "main"
    with pytest.raises(ValidationError):
        VllmPlanRequest.model_validate(data)
    data = request_data()
    data["candidate"]["model_name"] = "--help"
    with pytest.raises(ValidationError):
        VllmPlanRequest.model_validate(data)
