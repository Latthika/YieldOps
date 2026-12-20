"""In-process service wrapper for the human-reviewed agent graph."""

from __future__ import annotations

import atexit
import hashlib
import json
import os
import secrets
import sqlite3
import tempfile
import time
from contextlib import ExitStack, contextmanager
from pathlib import Path
from threading import RLock
from typing import Any, Iterator
from uuid import uuid4

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.types import Command

from .benchmark_probe import SimulatedComparison, SimulatorBenchmark
from .benchmark_tools import BenchmarkToolRequest, TaskComparisonToolRequest
from .diagnostics import DiagnosticSeries
from .local_benchmark import LocalBenchmarkRequest
from .reasoning import OpenAICompatibleReasoner
from .schemas import (
    ApprovalDecision,
    CandidateEvidence,
    InfrastructureSignals,
    OptimizationConstraints,
    OptimizationObjective,
)
from .workflow import build_agent_graph, initial_state


class AgentWorkflowService:
    """Manage workflow threads and one-time local approval capabilities.

    SQLite makes checkpoints and single-use approval capabilities survive a
    process restart. It remains a single-host store, not a multi-host database.
    """

    def __init__(self, checkpoint_db_path: str | None = None) -> None:
        self._lock = RLock()
        self._connection: sqlite3.Connection | None = None
        self._checkpoint_identity: str | None = None
        self._tokens: dict[str, tuple[str, float]] = {}
        checkpointer = InMemorySaver()
        if checkpoint_db_path:
            self._checkpoint_identity = (
                ":memory:"
                if checkpoint_db_path == ":memory:"
                else str(Path(checkpoint_db_path).resolve())
            )
            if checkpoint_db_path != ":memory:":
                Path(checkpoint_db_path).parent.mkdir(parents=True, exist_ok=True)
            self._connection = sqlite3.connect(
                checkpoint_db_path, timeout=10, check_same_thread=False
            )
            self._connection.execute("PRAGMA journal_mode=WAL")
            self._connection.execute("PRAGMA synchronous=FULL")
            self._connection.execute(
                """CREATE TABLE IF NOT EXISTS yieldops_approval_tokens (
                    thread_id TEXT PRIMARY KEY,
                    token_sha256 TEXT NOT NULL,
                    expires_at REAL NOT NULL,
                    approval_status TEXT NOT NULL DEFAULT 'available',
                    decision_json TEXT,
                    result_json TEXT
                )"""
            )
            for column, definition in (
                ("approval_status", "TEXT NOT NULL DEFAULT 'available'"),
                ("decision_json", "TEXT"),
                ("result_json", "TEXT"),
            ):
                try:
                    self._connection.execute(
                        f"ALTER TABLE yieldops_approval_tokens ADD COLUMN {column} {definition}"
                    )
                except sqlite3.OperationalError as exc:
                    if "duplicate column name" not in str(exc):
                        raise
            self._connection.commit()
            from langgraph.checkpoint.sqlite import SqliteSaver

            checkpointer = SqliteSaver(
                self._connection,
                serde=JsonPlusSerializer(allowed_msgpack_modules=[]),
            )
            checkpointer.setup()
        self._graph = build_agent_graph(
            reasoner=OpenAICompatibleReasoner.from_environment(),
            checkpointer=checkpointer,
        )

    @classmethod
    def from_environment(cls) -> "AgentWorkflowService":
        """Select explicitly configured checkpoint storage."""
        dsn = os.environ.get("YIELDOPS_AGENT_POSTGRES_DSN", "").strip()
        sqlite_path = os.environ.get("YIELDOPS_AGENT_CHECKPOINT_DB_PATH", "").strip()
        if dsn and sqlite_path:
            raise ValueError("configure only one agent checkpoint store")
        if dsn:
            return PostgresAgentWorkflowService(dsn)
        return cls(sqlite_path or None)

    def start(
        self,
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
    ) -> dict[str, Any]:
        thread_id = str(uuid4())
        config = {"configurable": {"thread_id": thread_id}}
        with self._lock:
            result = self._graph.invoke(
                initial_state(
                    telemetry_records=telemetry_records,
                    infrastructure=infrastructure,
                    candidates=candidates,
                    constraints=constraints,
                    objective=objective,
                    benchmark_tool=benchmark_tool,
                    task_comparison=task_comparison,
                    diagnostic_series=diagnostic_series,
                    simulator_benchmark=simulator_benchmark,
                    simulated_comparison=simulated_comparison,
                    local_benchmark=local_benchmark,
                ),
                config=config,
            )
        awaiting = bool(result.get("__interrupt__"))
        token = None
        if awaiting:
            token = secrets.token_urlsafe(32)
            with self._lock:
                self._save_token(thread_id, token)
        return {
            **self._public_state(result),
            "thread_id": thread_id,
            "status": "awaiting_approval" if awaiting else "complete",
            "approval_token": token,
        }

    def approve(
        self, thread_id: str, token: str, decision: ApprovalDecision
    ) -> dict[str, Any] | None:
        with self._lock:
            if self._connection is not None:
                with self._durable_approval_lock(thread_id):
                    return self._approve_durable(thread_id, token, decision)
            if not self._consume_token(thread_id, token):
                return None
            result = self._graph.invoke(
                Command(resume=decision.model_dump(mode="json")),
                config={"configurable": {"thread_id": thread_id}},
            )
            return self._completion_response(result, thread_id)

    @contextmanager
    def _durable_approval_lock(self, thread_id: str) -> Iterator[None]:
        """Serialize a thread's full approval transition across local processes.

        SQLite transactions protect individual database writes, but the approval
        also reads and resumes a LangGraph checkpoint between writes. A POSIX
        advisory file lock protects that whole read-resume-save sequence and is
        released by the operating system if the process exits unexpectedly.
        """
        if self._checkpoint_identity is None:
            yield
            return
        try:
            import fcntl
        except ImportError as exc:  # pragma: no cover - platform-specific branch
            raise RuntimeError(
                "durable agent approvals require POSIX file locking"
            ) from exc
        lock_key = hashlib.sha256(
            f"{self._checkpoint_identity}\0{thread_id}".encode("utf-8")
        ).hexdigest()
        lock_dir = (
            Path(tempfile.gettempdir()) / f"yieldops-approval-locks-{os.getuid()}"
        )
        lock_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.chmod(lock_dir, 0o700)
        lock_path = lock_dir / f"{lock_key}.lock"
        lock_fd = os.open(
            lock_path,
            os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0),
            0o600,
        )
        with os.fdopen(lock_fd, "r+") as lock_file:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)

    def _approve_durable(
        self, thread_id: str, token: str, decision: ApprovalDecision
    ) -> dict[str, Any] | None:
        decision_data = decision.model_dump(mode="json")
        decision_json = json.dumps(decision_data, sort_keys=True, separators=(",", ":"))
        token_state = self._begin_durable_approval(thread_id, token, decision_json)
        if token_state is None:
            return None
        if token_state[0] == "complete":
            return json.loads(token_state[1])

        config = {"configurable": {"thread_id": thread_id}}
        snapshot = self._graph.get_state(config)
        if snapshot.values.get("approval_decision") is not None:
            if snapshot.values["approval_decision"] != decision_data:
                return None
            response = self._completion_response(snapshot.values, thread_id)
        elif snapshot.next:
            result = self._graph.invoke(
                Command(resume=decision_data),
                config=config,
            )
            response = self._completion_response(result, thread_id)
        else:
            return None
        self._save_completion(thread_id, decision_json, response)
        return response

    def _begin_durable_approval(
        self, thread_id: str, token: str, decision_json: str
    ) -> tuple[str, str] | None:
        assert self._connection is not None
        digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
        connection = self._connection
        connection.execute("BEGIN IMMEDIATE")
        try:
            row = connection.execute(
                """SELECT token_sha256, expires_at, approval_status,
                          decision_json, result_json
                   FROM yieldops_approval_tokens WHERE thread_id = ?""",
                (thread_id,),
            ).fetchone()
            if row is None or row[1] <= time.time():
                connection.execute(
                    "DELETE FROM yieldops_approval_tokens WHERE thread_id = ?",
                    (thread_id,),
                )
                connection.commit()
                return None
            if not secrets.compare_digest(row[0], digest):
                connection.rollback()
                return None
            if row[2] == "complete":
                if row[3] != decision_json or row[4] is None:
                    connection.rollback()
                    return None
                connection.commit()
                return "complete", row[4]
            if row[2] == "processing" and row[3] != decision_json:
                connection.rollback()
                return None
            connection.execute(
                """UPDATE yieldops_approval_tokens
                   SET approval_status = 'processing', decision_json = ?
                   WHERE thread_id = ?""",
                (decision_json, thread_id),
            )
            connection.commit()
            return "processing", ""
        except Exception:
            connection.rollback()
            raise

    def _save_completion(
        self, thread_id: str, decision_json: str, response: dict[str, Any]
    ) -> None:
        assert self._connection is not None
        self._connection.execute(
            """UPDATE yieldops_approval_tokens
               SET approval_status = 'complete', decision_json = ?, result_json = ?
               WHERE thread_id = ?""",
            (
                decision_json,
                json.dumps(response, sort_keys=True, separators=(",", ":")),
                thread_id,
            ),
        )
        self._connection.commit()

    @staticmethod
    def _completion_response(result: dict[str, Any], thread_id: str) -> dict[str, Any]:
        return {
            **AgentWorkflowService._public_state(result),
            "thread_id": thread_id,
            "status": "complete",
        }

    def _save_token(self, thread_id: str, token: str) -> None:
        digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
        expires_at = time.time() + 900
        if self._connection is None:
            now = time.monotonic()
            self._tokens = {
                key: value for key, value in self._tokens.items() if value[1] > now
            }
            self._tokens[thread_id] = (digest, now + 900)
            return
        self._connection.execute(
            "DELETE FROM yieldops_approval_tokens WHERE expires_at <= ?", (time.time(),)
        )
        self._connection.execute(
            """INSERT OR REPLACE INTO yieldops_approval_tokens
               (thread_id, token_sha256, expires_at, approval_status,
                decision_json, result_json)
               VALUES (?, ?, ?, 'available', NULL, NULL)""",
            (thread_id, digest, expires_at),
        )
        self._connection.commit()

    def _consume_token(self, thread_id: str, token: str) -> bool:
        """Consume the non-durable capability used by the in-memory backend."""
        digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
        stored = self._tokens.get(thread_id)
        if stored is None:
            return False
        expected, expires_at = stored
        if expires_at <= time.monotonic():
            self._tokens.pop(thread_id, None)
            return False
        if not secrets.compare_digest(expected, digest):
            return False
        del self._tokens[thread_id]
        return True

    def close(self) -> None:
        """Close the optional local SQLite connection (used during shutdown/tests)."""
        with self._lock:
            if self._connection is not None:
                self._connection.close()
                self._connection = None

    @staticmethod
    def _public_state(result: dict[str, Any]) -> dict[str, Any]:
        return {
            key: result.get(key)
            for key in (
                "workload_profile",
                "workload_interpretation",
                "infrastructure_findings",
                "infrastructure_interpretation",
                "candidate_evaluation",
                "benchmark_review",
                "policy_status",
                "recommendation",
                "approval_decision",
                "execution_performed",
            )
        }


class PostgresAgentWorkflowService(AgentWorkflowService):
    """Share checkpoints and serialize approval transitions across hosts."""

    def __init__(self, dsn: str) -> None:
        import psycopg
        from langgraph.checkpoint.postgres import PostgresSaver
        from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

        self._lock = RLock()
        self._dsn = dsn
        self._connect = psycopg.connect
        self._resources = ExitStack()
        try:
            saver = self._resources.enter_context(PostgresSaver.from_conn_string(dsn))
            saver.serde = JsonPlusSerializer(allowed_msgpack_modules=[])
            # Serialize first-time migrations across application instances.
            with self._connect(dsn, autocommit=True) as connection:
                connection.execute("SELECT pg_advisory_lock(72403103)")
                try:
                    saver.setup()
                    connection.execute(
                        "CREATE TABLE IF NOT EXISTS yieldops_agent_approval_tokens ("
                        "thread_id TEXT PRIMARY KEY, token_sha256 TEXT NOT NULL, "
                        "expires_at DOUBLE PRECISION NOT NULL, "
                        "approval_status TEXT NOT NULL, decision_json TEXT, result_json TEXT)"
                    )
                finally:
                    connection.execute("SELECT pg_advisory_unlock(72403103)")
            self._graph = build_agent_graph(
                reasoner=OpenAICompatibleReasoner.from_environment(),
                checkpointer=saver,
            )
            atexit.register(self.close)
        except Exception:
            self._resources.close()
            raise

    @contextmanager
    def _durable_approval_lock(self, thread_id: str) -> Iterator[None]:
        # A dedicated session holds the lock through graph I/O and result saving.
        key = int.from_bytes(
            hashlib.sha256(("yieldops-agent:" + thread_id).encode()).digest()[:8],
            "big",
            signed=True,
        )
        with self._connect(self._dsn, autocommit=True) as connection:
            connection.execute("SELECT pg_advisory_lock(%s)", (key,))
            try:
                yield
            finally:
                connection.execute("SELECT pg_advisory_unlock(%s)", (key,))

    def approve(
        self, thread_id: str, token: str, decision: ApprovalDecision
    ) -> dict[str, Any] | None:
        with self._lock, self._durable_approval_lock(thread_id):
            return self._approve_durable(thread_id, token, decision)

    def ready(self) -> bool:
        """Check shared approval storage and the checkpoint table."""
        with self._connect(self._dsn, connect_timeout=2) as connection:
            connection.execute(
                "SELECT thread_id FROM yieldops_agent_approval_tokens LIMIT 0"
            )
            connection.execute("SELECT thread_id FROM checkpoints LIMIT 0")
        return True

    def _save_token(self, thread_id: str, token: str) -> None:
        digest = hashlib.sha256(token.encode()).hexdigest()
        with self._connect(self._dsn) as connection:
            connection.execute(
                "DELETE FROM yieldops_agent_approval_tokens WHERE expires_at <= %s",
                (time.time(),),
            )
            connection.execute(
                "INSERT INTO yieldops_agent_approval_tokens "
                "(thread_id, token_sha256, expires_at, approval_status) "
                "VALUES (%s, %s, %s, 'available')",
                (thread_id, digest, time.time() + 900),
            )

    def _begin_durable_approval(
        self, thread_id: str, token: str, decision_json: str
    ) -> tuple[str, str] | None:
        digest = hashlib.sha256(token.encode()).hexdigest()
        with self._connect(self._dsn) as connection:
            row = connection.execute(
                "SELECT token_sha256, expires_at, approval_status, decision_json, "
                "result_json FROM yieldops_agent_approval_tokens "
                "WHERE thread_id = %s FOR UPDATE",
                (thread_id,),
            ).fetchone()
            if row is None or row[1] <= time.time():
                return None
            if not secrets.compare_digest(row[0], digest):
                return None
            if row[2] == "complete":
                return (
                    ("complete", row[4]) if row[3] == decision_json and row[4] else None
                )
            if row[2] == "processing" and row[3] != decision_json:
                return None
            connection.execute(
                "UPDATE yieldops_agent_approval_tokens SET approval_status = 'processing', "
                "decision_json = %s WHERE thread_id = %s",
                (decision_json, thread_id),
            )
        return "processing", ""

    def _save_completion(
        self, thread_id: str, decision_json: str, response: dict[str, Any]
    ) -> None:
        with self._connect(self._dsn) as connection:
            connection.execute(
                "UPDATE yieldops_agent_approval_tokens SET approval_status = 'complete', "
                "decision_json = %s, result_json = %s WHERE thread_id = %s",
                (decision_json, json.dumps(response, sort_keys=True), thread_id),
            )

    def close(self) -> None:
        with self._lock:
            self._resources.close()


agent_workflow_service = AgentWorkflowService.from_environment()
