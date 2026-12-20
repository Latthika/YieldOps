"""Opt-in shared checkpoint tests against a disposable PostgreSQL database."""

import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest

DSN = os.environ.get("YIELDOPS_TEST_POSTGRES_DSN")
pytestmark = pytest.mark.skipif(
    not DSN, reason="dedicated PostgreSQL test DSN not configured"
)


def test_shared_checkpoint_restart_and_concurrent_approval(monkeypatch):
    import psycopg
    from psycopg import sql
    from psycopg.conninfo import make_conninfo

    from tests.unit.test_agent_workflow import _inputs
    from yieldops.agents.schemas import (
        ApprovalDecision,
        CandidateEvidence,
        InfrastructureSignals,
        OptimizationConstraints,
        OptimizationObjective,
    )
    from yieldops.agents.service import PostgresAgentWorkflowService

    schema = "yieldops_agent_test_" + uuid4().hex
    with psycopg.connect(DSN, autocommit=True) as connection:
        connection.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
    services = []
    try:
        isolated = make_conninfo(DSN, options=f"-c search_path={schema}")
        from yieldops.agents.service import AgentWorkflowService

        monkeypatch.setenv("YIELDOPS_AGENT_POSTGRES_DSN", isolated)
        monkeypatch.delenv("YIELDOPS_AGENT_CHECKPOINT_DB_PATH", raising=False)
        first = AgentWorkflowService.from_environment()
        assert isinstance(first, PostgresAgentWorkflowService)
        services.append(first)
        started = first.start(
            telemetry_records=[],
            infrastructure=InfrastructureSignals(),
            candidates=[CandidateEvidence.model_validate(_inputs()["candidates"][0])],
            constraints=OptimizationConstraints(
                max_p95_latency_ms=200, min_quality_accuracy=0.8, max_error_rate=0.02
            ),
            objective=OptimizationObjective.MAXIMIZE_THROUGHPUT,
        )
        assert started["status"] == "awaiting_approval"
        first.close()
        services.remove(first)
        workers = [PostgresAgentWorkflowService(isolated) for _ in range(2)]
        services.extend(workers)
        assert all(worker.ready() for worker in workers)
        decision = ApprovalDecision(approved=True, reviewer="shared-test")
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(
                executor.map(
                    lambda worker: worker.approve(
                        started["thread_id"], started["approval_token"], decision
                    ),
                    workers,
                )
            )
        assert results[0] == results[1]
        assert results[0]["policy_status"] == "approved_for_future_execution"
        assert results[0]["execution_performed"] is False
        assert (
            workers[0].approve(
                started["thread_id"],
                started["approval_token"],
                ApprovalDecision(approved=False, reviewer="shared-test"),
            )
            is None
        )
        assert workers[0].approve(started["thread_id"], "x" * 40, decision) is None

        second = workers[0].start(
            telemetry_records=[],
            infrastructure=InfrastructureSignals(),
            candidates=[CandidateEvidence.model_validate(_inputs()["candidates"][0])],
            constraints=OptimizationConstraints(
                max_p95_latency_ms=200, min_quality_accuracy=0.8, max_error_rate=0.02
            ),
            objective=OptimizationObjective.MAXIMIZE_THROUGHPUT,
        )

        def fail_save(*args, **kwargs):
            raise RuntimeError("simulated result save failure")

        monkeypatch.setattr(workers[0], "_save_completion", fail_save)
        with pytest.raises(RuntimeError, match="simulated result save failure"):
            workers[0].approve(second["thread_id"], second["approval_token"], decision)
        recovered = workers[1].approve(
            second["thread_id"], second["approval_token"], decision
        )
        assert recovered["policy_status"] == "approved_for_future_execution"
    finally:
        for service in services:
            service.close()
        with psycopg.connect(DSN, autocommit=True) as connection:
            connection.execute(
                sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema))
            )
