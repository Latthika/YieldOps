# Agent Design: Current State and Requirements

## Current five-role implementation (Days 56–70 prototype)

`src/yieldops/agents/workflow.py` builds a fixed sequential LangGraph with five nodes: WorkloadProfiler, InfrastructureDiagnostician, Optimizer, BenchmarkEvaluator, and PolicyApproval. Typed Pydantic contracts live in `schemas.py`; deterministic tools live in `tools.py`. The API exposes `POST /v1/agents/optimization/assess` and `POST /v1/agents/optimization/{thread_id}/approval`.

The graph's shared state carries prompt-free telemetry, caller-supplied infrastructure observations, candidate benchmark evidence, explicit constraints, results, approval state, and an append-only event list. The profiler and diagnostician can request an optional structured narrative from an OpenAI-compatible endpoint, but their deterministic outputs remain authoritative. An LLM is not used for arithmetic, candidate ranking, evidence checks, or approval decisions.

The policy node uses LangGraph `interrupt()` to pause on a recommendation. A reviewer resumes with an explicit approve/reject decision. Approval means only “approved for future execution”; `execution_performed` remains false and no infrastructure mutation tool exists. If no candidate is feasible or independent verification fails, the graph blocks without asking for approval.

## Runtime and safety limits

- Install the optional extra with `uv sync --extra agents`; ordinary API usage does not require LangGraph. This extra now includes LangGraph's SQLite checkpoint package.
- Without `YIELDOPS_AGENT_CHECKPOINT_DB_PATH`, `InMemorySaver` and the approval-token registry remain process-local. When the path is set, LangGraph checkpoints and approval-token hash, expiry, decision, and result are stored in SQLite and survive a service restart.
- Durable approval retries are idempotent: the exact same token and decision returns the saved response; a different decision is rejected. A per-thread POSIX advisory lock serializes checkpoint read/resume/save across local service processes; the operating system releases it if a process exits. The token expires after 15 minutes, and SQLite stores only its SHA-256 digest, not the token. Durable state is still single-host, unencrypted by this application, and not a substitute for user identity or reviewer authorization.
- Candidate benchmarks are supplied by the API caller. The workflow audits stated provenance and explicit constraints but does not run benchmarks itself. Synthetic quality evidence is rejected unless a request explicitly allows it.
- Cost can be estimated and labeled, but is not an invoice or savings measurement. Cost objectives and limits require measured or estimated cost provenance. Infrastructure signals are not inferred when missing.
- Narrative requests retry transient network errors and HTTP 429/502/503/504 up to three attempts. Other tools have no general retry policy. There is no Windows file lock, LangSmith integration, infrastructure tool or automatic execution. Optional PostgreSQL checkpointing and session locks support shared approval state, with local integration verification only. Durable approval retries cover only the same token and decision; the audit list is an in-state event trail, not tamper-resistant compliance logging.

## Engineering concepts

A **state graph** is a workflow where each node receives shared state and returns updates. An **edge** defines which node runs next. A **checkpointer** saves a thread's state so it can resume after the human pause. In-memory storage is convenient for tests but disappears on restart; configured SQLite checkpointing retains it on one host. **Deterministic tools** make policy and calculations repeatable, while an LLM may only phrase a summary of supplied facts. **Human-in-the-loop** here means the graph pauses and records a reviewer's choice before any future executor could be added. A **critical section** is the multi-step portion that must not overlap; the file lock protects the checkpoint-read through result-save sequence. This is broader than a SQLite transaction, which only makes an individual transaction atomic.

## Verification

Optional diagnostic series produce ranked correlation hypotheses. The benchmark node can invoke a fixed routing evaluation tool and require agreement with the selected candidate. Conditional graph edges skip review when no candidate qualifies. See `docs/LEARNING_GUIDE_DIAGNOSTICS.md` for assumptions.

The offline policy evaluator runs five synthetic scenarios with expected decisions and checks that execution never occurs. See `scripts/evaluate_agent_policy.py` and [experiments](EXPERIMENTS.md). Its fixture provenance fields do not establish real benchmark evidence.

`tests/unit/test_agent_tools.py`, `tests/unit/test_agent_workflow.py`, and `tests/integration/test_agent_api.py` cover missing GPU evidence, constraint/provenance filtering, graph pause/resume, restart recovery using a new service instance, hashed token storage, same-decision idempotency, different-decision rejection, recovery before graph resume and after result persistence failure, per-thread serialization across two service instances and two spawned OS processes, API token rejection, independent cost-evidence validation, and the invariant that approval never executes a change. The current full suite result is recorded in `PROJECT_STATUS.md` after verification.

An optional bounded simulator probe executes in-process requests during benchmark review. An optional `simulated_comparison` runs identical synthetic requests against baseline and candidate timing settings. The result reports simulated mean and P95 latency and their P95 difference. It cannot establish real model quality or capacity and does not change the approval gate. Request count is limited to 100 and concurrency to four.

## Shared PostgreSQL checkpoints

Set `YIELDOPS_AGENT_POSTGRES_DSN` with the `agents`, `postgres` and
`shared-agents` extras installed. Leave the SQLite checkpoint path empty.
LangGraph stores checkpoint history in PostgreSQL. A separate token table
stores digests, expiry, decisions and cached results. A session advisory lock
serializes the full approval transition across workers using the same database.
An identical retry returns the cached result. Conflicting decisions are rejected.

The lock requires a live dedicated database session throughout the transition.
Connection loss, database failover and multi-host deployment still require
operational validation. Configure controlled migrations, database permissions,
retention and backups. The local PostgreSQL integration test exercises two
service instances and recovery after result-save failure. See the local PostgreSQL integration tests for recovery coverage.

## Matched benchmark evidence

`scripts/assess_matched_report.py` converts a saved matched report into candidate evidence and runs the local review graph. It requires measured provenance and a model revision. Synthetic evidence needs explicit opt-in. The CLI omits approval tokens and never executes changes.

## Multi-task comparison review

An optional `task_comparison` request supplies a baseline, candidate, explicit limits and candidate ID. The benchmark evaluator recomputes the decision and checks that the selected candidate agrees on model, dataset hash, concurrency, quality, latency, throughput, reliability and any supplied cost estimate. A failed comparison blocks approval. The tool reads supplied reports and cannot change infrastructure. Synthetic evidence requires explicit opt-in.

For cross-model review, set `task_comparison.compare_models` to true and provide the candidate's `model_revision`. The evaluator checks the revision against the candidate report before requesting approval. Matching hardware and allocation identifiers are caller declarations. Approval records a decision and performs no deployment.

## Opt-in local benchmark

The benchmark node can run a fixed classification smoke set against an
operator-configured OpenAI-compatible loopback server. Set
`YIELDOPS_BENCHMARK_BASE_URL` to a literal loopback HTTP URL ending in
`/v1` and `YIELDOPS_BENCHMARK_MODEL` to the served model identifier.
An optional `YIELDOPS_BENCHMARK_API_KEY` is sent to that server.
The assessment request accepts `local_benchmark` with repetitions from 1–3
and concurrency from 1–2. Callers cannot supply URLs or prompts. Proxy
environment variables and redirects are disabled for this client.

The gate requires synthetic opt-in and matching model, dataset, concurrency
and sample count. Observed quality, latency, throughput and reliability must
support the selected candidate and constraints. Missing configuration or failed
checks block approval. This small set repeats four examples and cannot establish
production quality or capacity. Cost and GPU evidence remain separate.
No infrastructure is changed.

## Agent tracing

With OTLP tracing enabled, each graph node emits an OpenTelemetry span
under the initiating API request. Approval resumes in a separate request
trace. Span attributes contain the fixed role and outcome only, including
awaiting approval and failure. Candidate identifiers, prompts and reviewer
names are excluded. Narrative retries may repeat a paid model request, so
operators should account for up to three attempts.
