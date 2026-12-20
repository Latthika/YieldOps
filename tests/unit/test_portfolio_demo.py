from scripts.run_portfolio_demo import (
    review_local_gate,
    review_saved_benchmark,
    review_vllm_plan,
)


def test_demo_reviews_saved_measured_benchmark_without_recommending():
    review = review_saved_benchmark()
    assert review["baseline"]["concurrency"] == 1
    assert review["candidate"]["concurrency"] == 4
    assert review["recommendation"] is None
    assert "candidate task accuracy below minimum" in review["rejection_reasons"]
    assert review["execution_performed"] is False


def test_demo_shows_saved_local_gate_and_unexecuted_plan():
    gate = review_local_gate()
    assert gate["successful_requests"] == gate["requests"] == 8
    assert gate["accuracy"] == 0.25
    assert gate["policy_status"] == "blocked_evidence_review_failed"
    assert gate["execution_performed"] is False
    plan = review_vllm_plan()
    assert plan["server_argv"][:2] == ["vllm", "serve"]
    assert plan["execution_performed"] is False
