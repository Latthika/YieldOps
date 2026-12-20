from scripts.evaluate_agent_policy import evaluate


def test_synthetic_policy_evaluation():
    result = evaluate()
    assert result["fixture_provenance"] == "synthetic"
    assert result["passed_count"] == result["case_count"] == 5
