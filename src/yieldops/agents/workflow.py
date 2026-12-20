"""Five-role LangGraph assessment workflow with deterministic decision tools."""

from __future__ import annotations

import operator
from datetime import datetime, timezone
from typing import Annotated, Any, TypedDict
from uuid import uuid4

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.errors import GraphInterrupt
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from yieldops.common.schemas import InferenceTelemetry
from yieldops.telemetry.tracing import Tracing, current_tracing

from .benchmark_probe import (
    SimulatedComparison,
    SimulatorBenchmark,
    run_simulated_comparison,
    run_simulator_benchmark,
)
from .benchmark_tools import (
    BenchmarkToolRequest,
    TaskComparisonToolRequest,
    run_benchmark_tool,
    run_task_comparison_tool,
)
from .diagnostics import DiagnosticSeries, rank_hypotheses
from .local_benchmark import LocalBenchmarkRequest, run_local_benchmark
from .reasoning import AgentReasoner
from .schemas import (
    ApprovalDecision,
    CandidateEvidence,
    InfrastructureSignals,
    OptimizationConstraints,
    OptimizationObjective,
)
from .tools import (
    diagnose_infrastructure_tool,
    evaluate_candidates_tool,
    profile_workload_tool,
    verify_benchmark_evidence_tool,
)


class AgentWorkflowState(TypedDict):
    """Serializable state shared between the five specialist nodes."""

    telemetry_records: list[dict[str, Any]]
    infrastructure: dict[str, Any]
    candidates: list[dict[str, Any]]
    constraints: dict[str, Any]
    objective: str
    benchmark_tool: dict[str, Any] | None
    task_comparison: dict[str, Any] | None
    diagnostic_series: dict[str, Any] | None
    simulator_benchmark: dict[str, Any] | None
    simulated_comparison: dict[str, Any] | None
    local_benchmark: dict[str, Any] | None
    workload_profile: dict[str, Any]
    workload_interpretation: str
    workload_interpretation_status: str
    infrastructure_findings: list[dict[str, Any]]
    infrastructure_interpretation: str
    infrastructure_interpretation_status: str
    candidate_evaluation: dict[str, Any]
    benchmark_review: dict[str, Any]
    recommendation: dict[str, Any] | None
    policy_status: str
    approval_decision: dict[str, Any] | None
    execution_performed: bool
    audit_events: Annotated[list[dict[str, Any]], operator.add]


def _event(role: str, status: str, detail: str) -> dict[str, str]:
    return {
        "event_id": str(uuid4()),
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "role": role,
        "status": status,
        "detail": detail,
    }


def _fallback_workload_summary(profile: dict[str, Any]) -> str:
    return (
        f"Profiled {profile['request_count']} retained requests; "
        f"{profile['successful_request_count']} succeeded and "
        f"{profile['failed_request_count']} failed. "
        f"Timing provenance counts: {profile['provenance_counts']}."
    )


def _fallback_diagnostic_summary(findings: list[dict[str, Any]]) -> str:
    missing = next(
        (
            finding.get("unavailable", [])
            for finding in findings
            if finding.get("kind") == "infrastructure_signal_inventory"
        ),
        [],
    )
    return (
        f"Deterministic diagnostic produced {len(findings)} evidence items. "
        f"Unavailable infrastructure signals: {', '.join(missing) if missing else 'none'}."
    )


def build_agent_graph(
    *,
    reasoner: AgentReasoner | None = None,
    checkpointer: Any | None = None,
    tracing: Tracing | None = None,
):
    """Compile a fixed five-role workflow; no node can mutate infrastructure."""

    def workload_profiler(state: AgentWorkflowState) -> dict[str, Any]:
        records = [
            InferenceTelemetry.model_validate(item)
            for item in state["telemetry_records"]
        ]
        profile = profile_workload_tool(records)
        summary = _fallback_workload_summary(profile)
        reasoner_status = "disabled"
        if reasoner is not None:
            try:
                narrative = reasoner.interpret(
                    "workload_profiler",
                    {
                        "request_count": profile["request_count"],
                        "successful_request_count": profile["successful_request_count"],
                        "failed_request_count": profile["failed_request_count"],
                        "provenance_counts": profile["provenance_counts"],
                        "by_model": profile["by_model"],
                        "by_task_category": profile["by_task_category"],
                    },
                )
                summary = narrative.summary
                reasoner_status = "llm_interpretation_unverified"
            except (
                Exception
            ) as exc:  # LLM prose is optional; deterministic profile is authoritative.
                reasoner_status = f"degraded:{type(exc).__name__}"
        return {
            "workload_profile": profile,
            "workload_interpretation": summary,
            "workload_interpretation_status": reasoner_status,
            "audit_events": [
                _event(
                    "workload_profiler",
                    "completed",
                    "Profiled retained prompt-free telemetry.",
                )
            ],
        }

    def infrastructure_diagnostician(state: AgentWorkflowState) -> dict[str, Any]:
        signals = InfrastructureSignals.model_validate(state["infrastructure"])
        findings = diagnose_infrastructure_tool(state["workload_profile"], signals)
        if state.get("diagnostic_series"):
            series = DiagnosticSeries.model_validate(state["diagnostic_series"])
            findings.append(
                {"kind": "ranked_hypotheses", "hypotheses": rank_hypotheses(series)}
            )
        summary = _fallback_diagnostic_summary(findings)
        reasoner_status = "disabled"
        if reasoner is not None:
            try:
                narrative = reasoner.interpret(
                    "infrastructure_diagnostician",
                    {"findings": findings},
                )
                summary = narrative.summary
                reasoner_status = "llm_interpretation_unverified"
            except (
                Exception
            ) as exc:  # Keep hard evidence and mark optional interpretation degraded.
                reasoner_status = f"degraded:{type(exc).__name__}"
        return {
            "infrastructure_findings": findings,
            "infrastructure_interpretation": summary,
            "infrastructure_interpretation_status": reasoner_status,
            "audit_events": [
                _event(
                    "infrastructure_diagnostician",
                    "completed",
                    "Inspected supplied signals; missing signals remain unknown.",
                )
            ],
        }

    def optimizer(state: AgentWorkflowState) -> dict[str, Any]:
        candidates = [
            CandidateEvidence.model_validate(item) for item in state["candidates"]
        ]
        constraints = OptimizationConstraints.model_validate(state["constraints"])
        objective = OptimizationObjective(state["objective"])
        evaluation = evaluate_candidates_tool(candidates, constraints, objective)
        recommendation = evaluation["selected_candidate"]
        return {
            "candidate_evaluation": evaluation,
            "recommendation": recommendation,
            "audit_events": [
                _event(
                    "optimization_agent",
                    "completed",
                    "Applied explicit constraints and deterministic ranking.",
                )
            ],
        }

    def benchmark_evaluator(state: AgentWorkflowState) -> dict[str, Any]:
        review = verify_benchmark_evidence_tool(state["candidate_evaluation"])
        if state.get("task_comparison"):
            request = TaskComparisonToolRequest.model_validate(state["task_comparison"])
            comparison = run_task_comparison_tool(request)
            selected = state["candidate_evaluation"].get("selected_candidate")
            evidence = comparison["candidate"]
            estimated_cost = evidence["estimated_cost_per_successful_request_usd"]
            agrees = (
                comparison["recommendation"] == "candidate"
                and selected is not None
                and selected["candidate_id"] == request.candidate_id
                and selected["model_name"] == request.candidate.model
                and (
                    not request.compare_models
                    or selected.get("model_revision")
                    == request.candidate.model_revision
                )
                and selected["concurrency"] == evidence["concurrency"]
                and selected["quality_dataset_id"] == request.candidate.dataset_sha256
                and selected["quality_dataset_provenance"]
                == request.candidate.dataset_provenance
                and abs(selected["quality_accuracy"] - evidence["accuracy"]) < 1e-9
                and abs(selected["p95_latency_ms"] - evidence["median_p95_ms"]) < 1e-9
                and abs(
                    selected["throughput_requests_per_second"]
                    - evidence["median_requests_per_second"]
                )
                < 1e-9
                and abs(selected["success_rate"] - (1 - evidence["error_rate"])) < 1e-9
                and (
                    selected["cost_per_successful_request_usd"] is None
                    or (
                        estimated_cost is not None
                        and selected["cost_provenance"] == "estimated"
                        and abs(
                            selected["cost_per_successful_request_usd"] - estimated_cost
                        )
                        < 1e-9
                    )
                )
            )
            review["task_comparison"] = comparison
            review["verified"] = bool(review["verified"] and agrees)
        if state.get("simulator_benchmark"):
            review["simulator_benchmark"] = run_simulator_benchmark(
                SimulatorBenchmark.model_validate(state["simulator_benchmark"])
            )
        if state.get("simulated_comparison"):
            review["simulated_comparison"] = run_simulated_comparison(
                SimulatedComparison.model_validate(state["simulated_comparison"])
            )
        if state.get("local_benchmark"):
            local = run_local_benchmark(
                LocalBenchmarkRequest.model_validate(state["local_benchmark"])
            )
            selected = state["candidate_evaluation"].get("selected_candidate")
            constraints = state["constraints"]
            passed = (
                local.get("status") == "completed"
                and selected is not None
                and local.get("model") == selected["model_name"]
                and local.get("concurrency") == selected["concurrency"]
                and local.get("dataset_id") == selected["quality_dataset_id"]
                and selected["quality_dataset_provenance"] == "synthetic"
                and local["quality"]["accuracy"] >= selected["quality_accuracy"]
                and local["quality"]["macro_f1"] >= selected["quality_macro_f1"]
                and local["request_count"] == selected["quality_sample_count"]
                and constraints["allow_synthetic_quality_evidence"]
                and local.get("p95_latency_ms") is not None
                and local["p95_latency_ms"] <= constraints["max_p95_latency_ms"]
                and local["p95_latency_ms"] <= selected["p95_latency_ms"]
                and local["requests_per_second"]
                >= selected["throughput_requests_per_second"]
                and (1 - local["failed_requests"] / local["request_count"])
                >= selected["success_rate"]
                and local["quality"]["accuracy"] >= constraints["min_quality_accuracy"]
                and local["failed_requests"] / local["request_count"]
                <= constraints["max_error_rate"]
            )
            review["local_benchmark"] = local
            review["local_benchmark_gate_passed"] = bool(passed)
            review["verified"] = bool(review["verified"] and passed)
        if state.get("benchmark_tool"):
            request = BenchmarkToolRequest.model_validate(state["benchmark_tool"])
            tool = run_benchmark_tool(request)
            selected = state["candidate_evaluation"].get("selected_candidate")
            policy = tool.report.get("selected_policy")
            agrees = (
                tool.status == "completed"
                and selected is not None
                and request.candidate_id_by_policy.get(policy)
                == selected["candidate_id"]
            )
            review["tool_result"] = tool.model_dump(mode="json")
            review["verified"] = bool(review["verified"] and agrees)
        return {
            "benchmark_review": review,
            "audit_events": [
                _event(
                    "benchmark_evaluation_agent",
                    "verified" if review["verified"] else "rejected",
                    "Rechecked measured evidence and configured constraints.",
                )
            ],
        }

    def policy_approval(state: AgentWorkflowState) -> dict[str, Any]:
        if state["recommendation"] is None:
            return {
                "policy_status": "blocked_no_feasible_candidate",
                "audit_events": [
                    _event(
                        "policy_approval_agent",
                        "blocked",
                        "No candidate passed every supplied evidence and constraint check.",
                    )
                ],
            }
        if not state["benchmark_review"].get("verified", False):
            return {
                "policy_status": "blocked_evidence_review_failed",
                "audit_events": [
                    _event(
                        "policy_approval_agent",
                        "blocked",
                        "Benchmark evaluator did not verify the recommendation.",
                    )
                ],
            }

        selected = state["recommendation"]
        constraints = state["constraints"]
        approval_payload = {
            "action": "approve_recommendation_for_future_execution",
            "candidate_id": selected["candidate_id"],
            "summary": "This workflow does not apply infrastructure or model changes.",
            "metrics": {
                "p95_latency_ms": selected["p95_latency_ms"],
                "throughput_requests_per_second": selected[
                    "throughput_requests_per_second"
                ],
                "success_rate": selected["success_rate"],
                "quality_accuracy": selected["quality_accuracy"],
                "quality_dataset_provenance": selected["quality_dataset_provenance"],
                "cost_per_successful_request_usd": selected[
                    "cost_per_successful_request_usd"
                ],
            },
            "constraints": constraints,
        }
        decision = ApprovalDecision.model_validate(
            interrupt(approval_payload, response_schema=ApprovalDecision)
        )
        status = "approved_for_future_execution" if decision.approved else "rejected"
        return {
            "approval_decision": decision.model_dump(mode="json"),
            "policy_status": status,
            "audit_events": [
                _event(
                    "policy_approval_agent",
                    status,
                    f"Reviewer {decision.reviewer} recorded a decision; no change was executed.",
                )
            ],
        }

    def traced_node(name, node):
        def invoke(state):
            active = tracing or current_tracing()
            if active is None:
                return node(state)
            with active.span(
                "agent." + name, attributes={"yieldops.agent.role": name}
            ) as span:
                try:
                    result = node(state)
                except GraphInterrupt:
                    if span is not None:
                        span.set_attribute(
                            "yieldops.agent.outcome", "awaiting_approval"
                        )
                    raise
                except Exception:
                    if span is not None:
                        span.set_attribute("yieldops.agent.outcome", "failed")
                    raise
                if span is not None:
                    span.set_attribute("yieldops.agent.outcome", "completed")
                return result

        return invoke

    builder = StateGraph(AgentWorkflowState)
    for name, node in (
        ("workload_profiler", workload_profiler),
        ("infrastructure_diagnostician", infrastructure_diagnostician),
        ("optimizer", optimizer),
        ("benchmark_evaluator", benchmark_evaluator),
        ("policy_approval", policy_approval),
    ):
        builder.add_node(name, traced_node(name, node))
    builder.add_edge(START, "workload_profiler")
    builder.add_edge("workload_profiler", "infrastructure_diagnostician")
    builder.add_edge("infrastructure_diagnostician", "optimizer")
    builder.add_conditional_edges(
        "optimizer",
        lambda state: "review" if state["recommendation"] is not None else "block",
        {"review": "benchmark_evaluator", "block": "policy_approval"},
    )
    builder.add_edge("benchmark_evaluator", "policy_approval")
    builder.add_edge("policy_approval", END)
    return builder.compile(checkpointer=checkpointer or InMemorySaver())


def initial_state(
    *,
    telemetry_records: list[dict[str, Any]],
    infrastructure: InfrastructureSignals,
    candidates: list[CandidateEvidence],
    constraints: OptimizationConstraints,
    objective: OptimizationObjective,
    benchmark_tool: BenchmarkToolRequest | None = None,
    task_comparison: TaskComparisonToolRequest | None = None,
    diagnostic_series: DiagnosticSeries | None = None,
    simulator_benchmark: SimulatorBenchmark | None = None,
    simulated_comparison: SimulatedComparison | None = None,
    local_benchmark: LocalBenchmarkRequest | None = None,
) -> AgentWorkflowState:
    """Create a validated JSON-compatible input state for the graph."""
    return {
        "telemetry_records": telemetry_records,
        "infrastructure": infrastructure.model_dump(mode="json"),
        "candidates": [item.model_dump(mode="json") for item in candidates],
        "constraints": constraints.model_dump(mode="json"),
        "objective": objective.value,
        "benchmark_tool": benchmark_tool.model_dump(mode="json")
        if benchmark_tool
        else None,
        "task_comparison": task_comparison.model_dump(mode="json")
        if task_comparison
        else None,
        "diagnostic_series": diagnostic_series.model_dump(mode="json")
        if diagnostic_series
        else None,
        "simulator_benchmark": simulator_benchmark.model_dump(mode="json")
        if simulator_benchmark
        else None,
        "simulated_comparison": simulated_comparison.model_dump(mode="json")
        if simulated_comparison
        else None,
        "local_benchmark": local_benchmark.model_dump(mode="json")
        if local_benchmark
        else None,
        "workload_profile": {},
        "workload_interpretation": "",
        "workload_interpretation_status": "disabled",
        "infrastructure_findings": [],
        "infrastructure_interpretation": "",
        "infrastructure_interpretation_status": "disabled",
        "candidate_evaluation": {},
        "benchmark_review": {},
        "recommendation": None,
        "policy_status": "pending",
        "approval_decision": None,
        "execution_performed": False,
        "audit_events": [],
    }
