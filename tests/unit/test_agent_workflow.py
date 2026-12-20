import multiprocessing
import sqlite3
import threading

from langgraph.types import Command

from yieldops.agents.benchmark_probe import SimulatedComparison, SimulatedServingConfig
from yieldops.agents.local_benchmark import LocalBenchmarkRequest
from yieldops.agents.schemas import (
    ApprovalDecision,
    CandidateEvidence,
    InfrastructureSignals,
    OptimizationConstraints,
    OptimizationObjective,
)
from yieldops.agents.service import AgentWorkflowService
from yieldops.agents.workflow import build_agent_graph, initial_state


def _inputs():
    candidate = CandidateEvidence(
        candidate_id="candidate-a",
        model_name="demo",
        concurrency=2,
        p95_latency_ms=100,
        p95_latency_provenance="measured",
        throughput_requests_per_second=10,
        throughput_provenance="measured",
        success_rate=1,
        reliability_provenance="measured",
        quality_accuracy=0.9,
        quality_macro_f1=0.9,
        quality_sample_count=20,
        quality_dataset_id="demo-heldout",
        quality_dataset_provenance="representative",
        quality_metric_provenance="measured",
    )
    return initial_state(
        telemetry_records=[],
        infrastructure=InfrastructureSignals(),
        candidates=[candidate],
        constraints=OptimizationConstraints(
            max_p95_latency_ms=200, min_quality_accuracy=0.8, max_error_rate=0.02
        ),
        objective=OptimizationObjective.MAXIMIZE_THROUGHPUT,
    )


def _approve_from_process(db_path, thread_id, token, decision_data, barrier, results):
    service = AgentWorkflowService(db_path)
    try:
        barrier.wait(timeout=10)
        result = service.approve(
            thread_id, token, ApprovalDecision.model_validate(decision_data)
        )
        results.put({"result": result})
    except Exception as exc:
        results.put({"error": f"{type(exc).__name__}: {exc}"})
    finally:
        service.close()


def test_five_roles_pause_for_approval_then_resume_without_execution():
    graph = build_agent_graph()
    config = {"configurable": {"thread_id": "test-thread"}}
    paused = graph.invoke(_inputs(), config=config)
    assert paused["__interrupt__"]
    assert [event["role"] for event in paused["audit_events"]] == [
        "workload_profiler",
        "infrastructure_diagnostician",
        "optimization_agent",
        "benchmark_evaluation_agent",
    ]
    complete = graph.invoke(
        Command(
            resume=ApprovalDecision(approved=True, reviewer="learner").model_dump()
        ),
        config=config,
    )
    assert complete["policy_status"] == "approved_for_future_execution"
    assert complete["execution_performed"] is False
    assert complete["audit_events"][-1]["role"] == "policy_approval_agent"


def test_benchmark_agent_runs_simulated_comparison_without_authorizing_it():
    state = _inputs()
    state["simulated_comparison"] = SimulatedComparison(
        request_count=3,
        baseline=SimulatedServingConfig(base_ttft_ms=40),
        candidate=SimulatedServingConfig(base_ttft_ms=10),
    ).model_dump(mode="json")
    result = build_agent_graph().invoke(
        state, config={"configurable": {"thread_id": "comparison-thread"}}
    )
    comparison = result["benchmark_review"]["simulated_comparison"]
    assert comparison["simulated_p95_delta_ms"] == -30
    assert comparison["usable_for_model_quality_or_capacity"] is False
    assert result["__interrupt__"]
    assert result["execution_performed"] is False


def test_local_benchmark_failure_blocks_approval(monkeypatch):
    monkeypatch.delenv("YIELDOPS_BENCHMARK_BASE_URL", raising=False)
    monkeypatch.delenv("YIELDOPS_BENCHMARK_MODEL", raising=False)
    state = _inputs()
    state["local_benchmark"] = LocalBenchmarkRequest().model_dump(mode="json")
    result = build_agent_graph().invoke(
        state, config={"configurable": {"thread_id": "local-rejected"}}
    )
    assert result["policy_status"] == "blocked_evidence_review_failed"
    assert not result.get("__interrupt__")
    assert result["execution_performed"] is False


def test_local_benchmark_gate_checks_matching_quality_and_dataset(monkeypatch):
    evidence = {
        "status": "completed",
        "model": "demo",
        "concurrency": 2,
        "dataset_id": "classification-smoke-v1",
        "request_count": 20,
        "failed_requests": 0,
        "p95_latency_ms": 100,
        "requests_per_second": 10,
        "quality": {"accuracy": 0.9, "macro_f1": 0.9},
    }
    monkeypatch.setattr(
        "yieldops.agents.workflow.run_local_benchmark", lambda _: evidence
    )
    state = _inputs()
    state["candidates"][0]["quality_dataset_id"] = "classification-smoke-v1"
    state["candidates"][0]["quality_dataset_provenance"] = "synthetic"
    state["constraints"]["allow_synthetic_quality_evidence"] = True
    state["local_benchmark"] = LocalBenchmarkRequest().model_dump(mode="json")
    graph = build_agent_graph()
    result = graph.invoke(state, config={"configurable": {"thread_id": "local-match"}})
    assert result["benchmark_review"]["local_benchmark_gate_passed"] is True
    assert result["__interrupt__"]
    evidence["quality"]["accuracy"] = 0.1
    result = graph.invoke(
        state, config={"configurable": {"thread_id": "local-mismatch"}}
    )
    assert result["policy_status"] == "blocked_evidence_review_failed"
    assert not result.get("__interrupt__")


def test_rejected_and_no_feasible_candidates_do_not_authorize_changes():
    graph = build_agent_graph()
    config = {"configurable": {"thread_id": "reject-thread"}}
    graph.invoke(_inputs(), config=config)
    rejected = graph.invoke(
        Command(resume={"approved": False, "reviewer": "learner"}), config=config
    )
    assert rejected["policy_status"] == "rejected"
    assert rejected["execution_performed"] is False

    state = _inputs()
    state["constraints"]["max_p95_latency_ms"] = 1
    blocked = graph.invoke(
        state, config={"configurable": {"thread_id": "blocked-thread"}}
    )
    assert blocked["policy_status"] == "blocked_no_feasible_candidate"
    assert not blocked.get("__interrupt__")


def test_sqlite_checkpoint_and_hashed_approval_survive_service_restart(tmp_path):
    database_path = tmp_path / "agent-state.sqlite3"
    first_service = AgentWorkflowService(str(database_path))
    started = first_service.start(
        telemetry_records=[],
        infrastructure=InfrastructureSignals(),
        candidates=[CandidateEvidence.model_validate(_inputs()["candidates"][0])],
        constraints=OptimizationConstraints(
            max_p95_latency_ms=200, min_quality_accuracy=0.8, max_error_rate=0.02
        ),
        objective=OptimizationObjective.MAXIMIZE_THROUGHPUT,
    )
    assert started["status"] == "awaiting_approval"
    approval_token = started["approval_token"]
    stored_digest = (
        sqlite3.connect(database_path)
        .execute(
            "SELECT token_sha256 FROM yieldops_approval_tokens WHERE thread_id = ?",
            (started["thread_id"],),
        )
        .fetchone()[0]
    )
    assert stored_digest != approval_token
    first_service.close()

    restarted_service = AgentWorkflowService(str(database_path))
    completed = restarted_service.approve(
        started["thread_id"],
        approval_token,
        ApprovalDecision(approved=True, reviewer="restart-test"),
    )
    assert completed is not None
    assert completed["policy_status"] == "approved_for_future_execution"
    assert completed["execution_performed"] is False
    replayed = restarted_service.approve(
        started["thread_id"],
        approval_token,
        ApprovalDecision(approved=True, reviewer="restart-test"),
    )
    assert replayed == completed
    assert (
        restarted_service.approve(
            started["thread_id"],
            approval_token,
            ApprovalDecision(approved=True, reviewer="different-decision"),
        )
        is None
    )
    restarted_service.close()


def test_durable_approval_retry_recovers_if_result_save_fails(tmp_path, monkeypatch):
    database_path = tmp_path / "agent-state.sqlite3"
    first_service = AgentWorkflowService(str(database_path))
    started = first_service.start(
        telemetry_records=[],
        infrastructure=InfrastructureSignals(),
        candidates=[CandidateEvidence.model_validate(_inputs()["candidates"][0])],
        constraints=OptimizationConstraints(
            max_p95_latency_ms=200, min_quality_accuracy=0.8, max_error_rate=0.02
        ),
        objective=OptimizationObjective.MAXIMIZE_THROUGHPUT,
    )
    decision = ApprovalDecision(approved=True, reviewer="recovery-test")

    def fail_result_persistence(*args, **kwargs):
        raise RuntimeError("simulated process failure after graph completion")

    monkeypatch.setattr(first_service, "_save_completion", fail_result_persistence)
    try:
        first_service.approve(started["thread_id"], started["approval_token"], decision)
    except RuntimeError as exc:
        assert "simulated process failure" in str(exc)
    else:
        raise AssertionError("failure injection did not trigger")
    first_service.close()

    restarted_service = AgentWorkflowService(str(database_path))
    recovered = restarted_service.approve(
        started["thread_id"], started["approval_token"], decision
    )
    assert recovered is not None
    assert recovered["approval_decision"]["reviewer"] == "recovery-test"
    assert recovered["execution_performed"] is False
    restarted_service.close()


def test_durable_approval_retry_recovers_if_graph_resume_never_starts(
    tmp_path, monkeypatch
):
    database_path = tmp_path / "agent-state.sqlite3"
    first_service = AgentWorkflowService(str(database_path))
    started = first_service.start(
        telemetry_records=[],
        infrastructure=InfrastructureSignals(),
        candidates=[CandidateEvidence.model_validate(_inputs()["candidates"][0])],
        constraints=OptimizationConstraints(
            max_p95_latency_ms=200, min_quality_accuracy=0.8, max_error_rate=0.02
        ),
        objective=OptimizationObjective.MAXIMIZE_THROUGHPUT,
    )
    decision = ApprovalDecision(approved=False, reviewer="pre-resume-failure")

    def fail_before_graph_resume(*args, **kwargs):
        raise RuntimeError("simulated process failure before graph resume")

    monkeypatch.setattr(first_service._graph, "invoke", fail_before_graph_resume)
    try:
        first_service.approve(started["thread_id"], started["approval_token"], decision)
    except RuntimeError as exc:
        assert "before graph resume" in str(exc)
    else:
        raise AssertionError("failure injection did not trigger")
    first_service.close()

    restarted_service = AgentWorkflowService(str(database_path))
    recovered = restarted_service.approve(
        started["thread_id"], started["approval_token"], decision
    )
    assert recovered is not None
    assert recovered["policy_status"] == "rejected"
    assert recovered["execution_performed"] is False
    restarted_service.close()


def test_separate_durable_service_instances_serialize_thread_approval(tmp_path):
    database_path = tmp_path / "agent-state.sqlite3"
    first_service = AgentWorkflowService(str(database_path))
    started = first_service.start(
        telemetry_records=[],
        infrastructure=InfrastructureSignals(),
        candidates=[CandidateEvidence.model_validate(_inputs()["candidates"][0])],
        constraints=OptimizationConstraints(
            max_p95_latency_ms=200, min_quality_accuracy=0.8, max_error_rate=0.02
        ),
        objective=OptimizationObjective.MAXIMIZE_THROUGHPUT,
    )
    second_service = AgentWorkflowService(str(database_path))
    original_invoke = first_service._graph.invoke
    resume_entered = threading.Event()
    resume_allowed = threading.Event()
    second_attempted = threading.Event()
    second_begin_called = threading.Event()
    second_resume_calls = 0

    def pause_first_resume(*args, **kwargs):
        resume_entered.set()
        assert resume_allowed.wait(timeout=5)
        return original_invoke(*args, **kwargs)

    second_original_invoke = second_service._graph.invoke

    def count_second_resume(*args, **kwargs):
        nonlocal second_resume_calls
        second_resume_calls += 1
        return second_original_invoke(*args, **kwargs)

    second_original_begin = second_service._begin_durable_approval

    def observe_second_begin(*args, **kwargs):
        second_begin_called.set()
        return second_original_begin(*args, **kwargs)

    first_service._graph.invoke = pause_first_resume
    second_service._graph.invoke = count_second_resume
    second_service._begin_durable_approval = observe_second_begin
    decision = ApprovalDecision(approved=True, reviewer="concurrency-test")
    results = []
    failures = []

    def approve(service, attempted=None):
        if attempted is not None:
            attempted.set()
        try:
            results.append(
                service.approve(
                    started["thread_id"], started["approval_token"], decision
                )
            )
        except Exception as exc:  # surface worker exceptions in the test thread
            failures.append(exc)

    first_thread = threading.Thread(target=approve, args=(first_service,))
    second_thread = threading.Thread(
        target=approve, args=(second_service, second_attempted)
    )
    first_thread.start()
    assert resume_entered.wait(timeout=5)
    second_thread.start()
    assert second_attempted.wait(timeout=5)
    assert not second_begin_called.wait(timeout=0.1)
    resume_allowed.set()
    first_thread.join(timeout=5)
    second_thread.join(timeout=5)

    assert not first_thread.is_alive()
    assert not second_thread.is_alive()
    assert failures == []
    assert len(results) == 2
    assert results[0] == results[1]
    assert second_resume_calls == 0
    first_service.close()
    second_service.close()


def test_separate_processes_serialize_durable_approval(tmp_path):
    database_path = tmp_path / "agent-state.sqlite3"
    service = AgentWorkflowService(str(database_path))
    started = service.start(
        telemetry_records=[],
        infrastructure=InfrastructureSignals(),
        candidates=[CandidateEvidence.model_validate(_inputs()["candidates"][0])],
        constraints=OptimizationConstraints(
            max_p95_latency_ms=200, min_quality_accuracy=0.8, max_error_rate=0.02
        ),
        objective=OptimizationObjective.MAXIMIZE_THROUGHPUT,
    )
    service.close()

    context = multiprocessing.get_context("spawn")
    barrier = context.Barrier(2)
    results = context.Queue()
    decision = ApprovalDecision(approved=True, reviewer="process-concurrency-test")
    args = (
        str(database_path),
        started["thread_id"],
        started["approval_token"],
        decision.model_dump(mode="json"),
        barrier,
        results,
    )
    workers = [
        context.Process(target=_approve_from_process, args=args) for _ in range(2)
    ]
    for worker in workers:
        worker.start()
    try:
        outcomes = [results.get(timeout=20) for _ in workers]
    finally:
        for worker in workers:
            worker.join(timeout=5)
            if worker.is_alive():
                worker.terminate()
                worker.join(timeout=5)

    assert all(worker.exitcode == 0 for worker in workers)
    assert all("error" not in outcome for outcome in outcomes), outcomes
    assert outcomes[0]["result"] == outcomes[1]["result"]
    assert outcomes[0]["result"]["policy_status"] == "approved_for_future_execution"
    assert outcomes[0]["result"]["execution_performed"] is False
