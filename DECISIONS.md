# Changelog

## 2026-12-19 — Add capacity scenarios

- Added a protected capacity estimate endpoint using a constant-rate fluid queue and supplied service rates. Added validation, tests and a learning guide.
- Full suite passed 101 tests in 2.97s. Ruff passed for 82 files and the lock check resolved 87 packages. No real GPU service rate was measured.

## 2026-12-19 — Add GPU-hour allocation estimates

- Added validated GPU billing intervals, explicit workload shares and a protected estimate endpoint. The calculation preserves unassigned cost and rejects overlapping intervals on the same GPU.
- Added unit and API tests and a learning guide. The data is hypothetical and no bill was verified. The first test run lacked loopback permission for two existing integration tests. After permission was granted, 96 tests passed in 2.85s. Ruff passed for 80 files and the lock check resolved 87 packages.

## 2026-12-19 — Review final acceptance

- Added a requirement-by-requirement evidence review and explicit remaining production work. The copied study package passed 89 tests with caches disabled.

## 2026-12-19 — Add optional MLflow tracking export

- Added an opt-in REST exporter for aggregate routing metrics and provenance to an explicitly selected MLflow server. No task contents are exported. The client marks failed logging attempts as failed runs.
- Mock transport tests passed. A live MLflow server was not exercised. Full suite passed 89 tests in 2.95s; Ruff passed for 77 files and the lock check resolved 87 packages.

## 2026-12-19 — Add portfolio demonstration and tighten cost evidence

- Added an isolated local demo combining routing, agent policy evaluation and application recovery. It passed without infrastructure changes.
- Cost-based agent decisions and independent review reject simulated or missing cost provenance. Added a regression test and a demonstration guide.
- Full suite passed 87 tests in 2.97s. Ruff passed for 74 Python files and the offline lock check resolved 87 packages.

## 2026-12-19 — Complete offline evaluation and finalization artifacts

- Added paired routing policy evaluation, a 40-task synthetic study and its report. The study uses hypothetical token rates and does not establish real savings.
- Added a five-case agent policy evaluation and report, tests, routing and policy learning guide, a 90-day schedule, and exactly three evidence-backed résumé bullets with STAR explanations.
- Full suite passed 86 tests in 2.84s. Ruff passed for 73 Python files and the offline lock check resolved 87 packages.

## 2026-12-19 — Verify native tracing and dashboard queries

- Added explicit bounded-memory Jaeger configuration and a native tracing verification script. Jaeger 2.23.0 returned two spans for the supplied trace ID without the prompt. The archive SHA-256 matched the official release.
- Extended the Grafana drill to query all three panels through the Grafana data source proxy against live native Prometheus and the temporary API. All returned data for simulated inference.
- Updated the Compose tracing overlay to mount the explicit Jaeger configuration. Container networking and browser rendering remain unverified.

## 2026-12-19 — Verify native Grafana provisioning

- Added `scripts/verify_grafana_provisioning.py` to start a temporary Grafana server with adapted provisioning paths and check the data source and dashboard through its authenticated API.
- Downloaded the official Grafana 13.4.0 Apple Silicon archive to a temporary directory and verified its published SHA-256. The API confirmed the Prometheus data source and all three panels. Browser rendering and Compose networking remain unverified.

## 2026-12-19 — Verify native Prometheus scraping and dashboard queries

- Added `scripts/verify_prometheus_scrape.py` to run a temporary authenticated API and native Prometheus instance, validate the adapted configuration with promtool, and query the dashboard expressions.
- Prometheus 3.17.0 for Apple Silicon was downloaded to a temporary directory and verified against the official release SHA-256. The drill returned one simulated request and data for all three dashboard queries. The failure-rate query now returns zero when there are no failures.
- Docker, Compose DNS, and Grafana rendering remain unverified.

## 2026-12-19 — Authenticate benchmark clients

- The workload runner accepts separate inference and telemetry credentials through `YIELDOPS_CLIENT_API_KEY` and `YIELDOPS_CLIENT_TELEMETRY_KEY`. The summary uses the inference credential when the second is unset. Tests verify the correct credential reaches each route without recording it in the report.
- Ruff passed and the full suite returned 82 passed in 2.97s.

## 2026-12-19 — Match quality evidence to concurrency candidates

- Extended `scripts/evaluate_model_quality.py` with configurable generation settings, bounded concurrency, dataset identity and provenance, model revision, and observed backend and served-model metadata. Authenticated clients can use `YIELDOPS_CLIENT_API_KEY`.
- Updated the optimizer and CLI to accept multiple quality reports and reject ambiguous matches or mismatched model revisions. Added evaluator and matching tests and updated learning and experiment documentation.
- The historical quality report was preserved. No fresh model benchmark was run. Verification returned 82 passed in 2.90s with Ruff checks passing.

## 2026-12-19 — Verify application recovery

- Added `scripts/run_recovery_drill.py` and an integration test. The drill starts a temporary API, records one simulated inference and a paused workflow, stops the API, snapshots and restores both SQLite databases, and restarts the API. It verifies the telemetry and resumes the approval without executing changes.
- Updated the runbook and project records. The local drill uses synthetic candidate evidence and temporary files. Container recovery and off-host backups remain unverified.
- Verification returned 78 passed in 2.91s, with Ruff checks passing and 87 packages resolved.

## 2026-12-19 — Add optional OpenTelemetry tracing

- Added a tracing extra with the OpenTelemetry SDK and OTLP HTTP exporter. Request and inference spans use operational attributes. Compatible backends receive W3C trace context.
- Added a Jaeger Compose overlay, tracing learning guide and ADR-026. Docker and Jaeger runtime remain unverified.
- Tests verify span parentage, incoming and outgoing trace context, and a decoded OTLP export received over local HTTP. Full suite passed 77 tests in 1.49s with agents and tracing extras. Ruff passed for 62 files and the lock check resolved 87 packages.

## 2026-12-19 — Add static API roles and reviewer attribution

- Added named bearer principals in `src/yieldops/api/security.py` with validated roles, unique subjects and token digests. The API checks roles for inference, telemetry, metrics, optimization assessment, and approval. Approval requires the reviewer field to match the authenticated subject. The legacy shared key retains all roles.
- Added a metrics-only credential for Prometheus in Compose. Structured request logs include the authenticated subject when available. Updated security guidance, configuration examples, architecture, plan, status, runbook, and ADR-025.
- Added unit and integration tests for role separation, invalid configurations, reviewer identity matching, and log attribution. The first run found an outdated observability assertion, which was updated for the metrics-only key.
- Verification in the isolated locked environment returned **73 passed in 0.88s**. Ruff lint and formatting passed for 60 Python files. The lock check resolved 79 packages. Docker runtime remains unverified.

## 2026-12-19 — Bound rate-limiter client state

- Fixed a memory-bound bug in `src/yieldops/api/rate_limit.py`: the previous stale-entry cleanup could leave more than 10,000 active addresses in memory. New addresses now trigger expired-window cleanup, then oldest-window eviction when the hard 10,000-address cap remains full.
- Added a capacity test in `tests/unit/test_rate_limit.py`; documented the memory bound and its fairness/security tradeoff in the rate-limit learning guide, security notes, engineering gaps, status, and ADR-024. Updated `.env.example` wording.
- Verification: **68 passed in 0.92s** in the isolated locked environment; Ruff lint passed on `src tests scripts`; format check reports **60 files already formatted**; lock check resolved **79 packages**. The capacity test proves the in-memory map remains at the configured cap under synthetic address churn; it does not prove distributed limits or resistance to spoofed clients.

## 2026-12-19 — Add optional local Prometheus and Grafana monitoring

- Added `monitoring/prometheus.yml` to scrape the API through Compose DNS with bearer credentials read from a Compose secret. Added Grafana data source/dashboard provisioning and `dashboards/yieldops-inference.json` for request rate, failure rate, and backend-reported p95 latency. Added an opt-in Compose profile with loopback-only ports, persistent Prometheus/Grafana volumes, seven-day Prometheus retention, and separate API/Grafana secrets; the default Compose API startup is unchanged.
- Added `tests/unit/test_observability_assets.py`, `docs/LEARNING_GUIDE_OBSERVABILITY.md`, optional-profile steps and limits in `docs/CONTAINER_DEPLOYMENT.md`, and updates to README, runbook, architecture, tech stack, engineering gaps, plan, status, and ADR-023. `.env.example` documents the second local-only secret.
- Verification: **67 passed in 0.92s** in the isolated locked environment; Ruff lint passed on `src tests scripts`; format check reports **60 files already formatted**; lock check resolved **79 packages**. Ruby Psych parsed Compose and all monitoring YAML; Python parsed dashboard JSON. Docker, live Prometheus scraping, PromQL execution, Grafana provisioning/login/rendering remain unverified because Docker is unavailable.
- Container versions were checked against the official [Prometheus releases](https://github.com/prometheus/prometheus/releases) and [Grafana releases](https://github.com/grafana/grafana/releases). Configuration follows the official [Prometheus scrape/auth reference](https://prometheus.io/docs/prometheus/latest/configuration/configuration/), [Compose secrets reference](https://docs.docker.com/reference/compose-file/secrets/), and [Grafana provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/) and [Docker secret configuration](https://grafana.com/docs/grafana/latest/setup-grafana/configure-docker/) guidance.

## 2026-12-19 — Serialize concurrent durable agent approvals

- Updated `src/yieldops/agents/service.py` to take a per-thread POSIX advisory file lock across durable approval validation, LangGraph checkpoint inspection/resume, and response persistence. The lock is keyed by database identity and thread, stored in a private per-user temporary directory, and is released automatically by the OS if a process exits.
- Added service-instance and spawned-process concurrency tests proving two approvals do not resume the same graph thread twice. Updated ADR-022, agent/architecture/security/learning/gap/plan/status documentation to explain the locking boundary, operating assumptions, and remaining multi-host/Windows limits.
- Verification: isolated locked environment **65 passed in 0.87s**; Ruff lint passed on `src tests scripts`; format check **59 files already formatted**; lock check **79 packages resolved**. An initial broad `ruff check .` scanned local `.tools/` and `.cache/` and failed on vendored interpreter/dependency files; the repository CI's explicit source/test/script scope passes.
- No Docker build, remote CI, deployment, benchmark, package installation, or publication was performed for this change.

## 2026-12-19 — Make durable approval retries idempotent

- Updated `src/yieldops/agents/service.py` and `yieldops_approval_tokens` with `available`/`processing`/`complete` state, the submitted decision, and a cached response. The approval path commits the decision before graph resume, then saves the result; a retry with the same token and decision returns the same result, while a changed decision remains rejected.
- On retry after process restart, the service inspects the LangGraph checkpoint. If failure occurs before graph resume, it resumes the paused thread; if graph completion was saved but response persistence failed, it reconstructs and persists the response without rerunning the approval node. Added unit failure-injection tests and HTTP-level idempotent retry/changed-decision assertions.
- Updated agent design, security notes, engineering gaps, decision record, plan, status, and learning guide to describe the exact idempotency guarantee and remaining cross-process/mid-node limits.
- Verification: isolated locked environment **63 passed in 0.36s**; Ruff lint passed; format check **59 files already formatted**; lock check **79 packages resolved**.

## 2026-12-19 — Add guarded SQLite restore command

- Added `src/yieldops/storage/sqlite_restore.py` and `scripts/restore_sqlite.py`. Restore requires explicit stopped-service confirmation, validates a staged database, makes a pre-restore rollback snapshot, removes old WAL/SHM/journal sidecars, and attempts automatic rollback if the replacement fails.
- Added tests for the confirmation gate, existing destination protection, stale sidecar cleanup, rollback copy preservation, and injected rename failure recovery. Added both maintenance scripts to the container image and documented local and Compose recovery commands; added ADR-021 and the agent/data-recovery learning material.
- Verification: isolated locked environment **61 passed in 0.28s**; Ruff lint passed; formatter check **59 files already formatted**; lock check **79 packages resolved**. Both backup and restore CLIs completed a temporary-database round trip, verified restored contents, and retained the prior database snapshot. Compose YAML and Dockerfile copy directives were checked; Docker/Compose recovery remains unverified.

## 2026-12-19 — Add consistent SQLite backup utility

- Added `src/yieldops/storage/sqlite_backup.py` and `scripts/backup_sqlite.py`. The utility snapshots a live database through SQLite's backup API, validates the temporary result with `PRAGMA integrity_check`, and publishes it atomically. Existing destinations are refused unless `--overwrite` is supplied.
- Added WAL-content, integrity, overwrite, and path validation tests. Added `docs/LEARNING_GUIDE_SQLITE_BACKUPS.md`, and documented local and Compose snapshot commands plus restore limitations in `docs/RUNBOOK.md`. Added `backups/` exclusions for Git and Docker contexts; updated project status, plan, gaps, stack, and decisions.
- Verification: full isolated suite **59 passed in 0.27s**; Ruff lint passed; formatter check **57 files already formatted**; lock check **79 packages resolved**. Both project CLIs start successfully after clearing macOS's hidden flag from the workspace editable-install `.pth` file. Docker backup commands remain unverified.

## 2026-12-19 — Persist paused agent workflows on one host

- Added maintained `langgraph-checkpoint-sqlite` 3.2.0 under the optional `agents` extra; the lockfile now resolves 79 packages. SQLite mode uses LangGraph's SQLite saver with a strict msgpack allowlist.
- `AgentWorkflowService` chooses SQLite checkpoints when `YIELDOPS_AGENT_CHECKPOINT_DB_PATH` is set; otherwise it keeps `InMemorySaver`. The same file stores a SHA-256 digest and expiry for each single-use approval token, never the raw token. Compose configures the named volume, and the container image now includes the agents extra.
- Added unit and HTTP integration coverage for service reconstruction, restart/resume, token digest storage, and replay rejection. Added `docs/LEARNING_GUIDE_AGENT_PERSISTENCE.md`; updated status, plan, architecture, security, stack, agent design, container deployment, and decisions.
- Verification: isolated locked environment **56 passed in 0.26s**; Ruff lint passed; formatter check **53 files already formatted**; lock check **79 packages resolved**. Docker build/runtime and remote CI remain unverified. SQLite is single-host and unencrypted by this application; automatic backup and crash recovery between token consumption and graph resume remain open work.

# 2026-12-19 — Add constrained analysis and request limiting

- Added a deterministic report-driven concurrency analyzer that computes the measured throughput/P95 frontier and withholds recommendations unless explicit constraints and matched quality evidence support them. Added CLI and aggregate JSON/Markdown analysis; current artifact explicitly withholds a recommendation due to mismatched synthetic quality evidence.
- Added an optional per-direct-IP fixed-window ASGI limiter with 429/Retry-After, health-probe exemption, environment validation, and Compose starter configuration. Added unit tests for limit, exemption, disabled mode, and invalid configuration.
- Added learning guides for report-based optimization and rate-limiting concepts; updated architecture, gaps, runbook, decisions, stack, plan, project status, and this changelog.
- Verification: isolated locked env **54 passed in 0.31s**; Ruff lint passed; formatter check **53 files already formatted**; lock check **76 packages resolved**; optimizer CLI help starts after clearing a hidden flag on the workspace editable-install `.pth` file. Docker and GitHub Actions remain unverified, and Metal is inaccessible from this sandbox.

## 2026-12-18 — Add privacy-preserving structured request logs

- Added `src/yieldops/api/request_logging.py` with JSON request events, generated `X-Request-ID`, status and elapsed time. It records route paths only and does not include query strings, request bodies, prompts, completion content, or headers.
- Added `tests/integration/test_request_logging.py` to assert correlation IDs and confirm prompt/API-key values do not enter logs. Full-suite verification is pending this entry; focused logging and inference integration tests: **7 passed in 0.15s**. Ruff lint passed and Ruff format check reported **46 files already formatted**.

## 2026-12-18 — Add continuous integration checks

- Pinned Ruff 0.17.7 in the development dependency group and lockfile. Formatted 32 existing Python source, test, and script files and organized imports; these edits are style-only.
- Added `[tool.ruff]` configuration and `.github/workflows/ci.yml`, pinned to immutable checkout and setup-uv action SHAs. CI installs Python 3.12 and locked dev/agent dependencies, then runs lint, formatting, lock, and pytest checks on pushes and pull requests.
- Updated `.gitignore` and `.dockerignore` to exclude environment secrets and local SQLite database/WAL files.
- Verified locally: **46 tests passed in 0.30s** in a fresh locked environment; lock check resolved **76 packages**, Ruff lint passed, Ruff format check reported **46 files already formatted**, and CI/Compose YAML parsed. GitHub Actions has not run because these changes remain local.

## 2026-12-18 — Add production-mode API-key authentication

- Added `src/yieldops/api/security.py` with strong-key configuration validation, constant-time bearer-key comparison, and the unauthenticated health probe exception. Protected inference, telemetry, metrics, and agent routes; production mode requires the key and disables Swagger, ReDoc, and OpenAPI routes.
- Added `YIELDOPS_API_KEY` and `YIELDOPS_ENV` configuration examples and documented the shared-key limits in `docs/SECURITY.md`, `docs/RUNBOOK.md`, and the README. Compose supports environment interpolation while remaining loopback-only by default.
- Added key configuration and API authorization tests. At the time: **45 passed in 0.30s**; lock check resolved **75 packages**; Compose YAML parsed.
- Limits: no user identity, roles, rate limiting, TLS, key rotation service, or managed secret integration. Environment variables are suitable only for local/trusted prototype deployment.

## 2026-12-18 — Add optional durable telemetry storage

- Added `SQLiteTelemetryStore` with versioned schema, WAL, full synchronous commits, unique request IDs, 10,000-record retention, stable ordering, and summary parity with the in-memory store.
- The API selects SQLite when `YIELDOPS_TELEMETRY_DB_PATH` is configured and sends blocking database operations to worker threads. Compose now mounts a named volume at `/var/lib/yieldops`; `.env.example` documents the optional setting and Dockerfile creates a correctly owned mount point.
- Added persistence, retention, duplicate rollback, multi-instance concurrent write, and end-to-end API reopen tests. Updated data model, architecture, telemetry, container, stack, readiness, learning, and decision docs.
- Verification: full suite **41 passed in 0.21s**; lock check resolved **75 packages**; Compose YAML parsed. The container itself remains unbuilt because Docker/Podman are absent. SQLite WAL's same-host/serialized-writer constraint is documented from [official SQLite documentation](https://www.sqlite.org/wal.html); Python uses the standard library [sqlite3 API](https://docs.python.org/3.12/library/sqlite3.html).

## 2026-12-18 — Prepare local container deployment

- Added `Dockerfile` with a two-stage locked Python build, minimal runtime stage, non-root UID, and `/health` image health check; added `.dockerignore` to exclude local environments, secrets, caches, model files, and the learning archive.
- Added `compose.yaml` for a loopback-only API with read-only filesystem, bounded temporary storage, dropped capabilities, no-new-privileges, and process limit. Added `docs/CONTAINER_DEPLOYMENT.md` and a README entry.
- Verified Compose YAML parses with Ruby Psych; full suite **36 passed in 0.28s**; lock check resolved **75 packages**. Docker and Podman executables are absent, so image build, container startup, and in-container health behavior remain unverified. No resources or costs incurred.
- Based on official Docker guidance for [multi-stage builds](https://docs.docker.com/build/building/multi-stage/), [build best practices](https://docs.docker.com/build/building/best-practices/), and [Compose health checks](https://docs.docker.com/compose/how-tos/startup-order/).

## 2026-12-18 — Add five-role agent workflow prototype

- Added typed agent contracts, deterministic workload profiling/infrastructure diagnosis/candidate ranking/evidence review, optional structured LLM narrative, LangGraph state machine, and in-memory workflow service.
- Added API routes `POST /v1/agents/optimization/assess` and `POST /v1/agents/optimization/{thread_id}/approval`. Review pauses before decision; approving does not execute a change. Caller-provided candidate evidence and constraints are required; synthetic quality evidence is disallowed by default.
- Added `tests/unit/test_agent_tools.py`, `tests/unit/test_agent_workflow.py`, and `tests/integration/test_agent_api.py`; updated `docs/AGENT_DESIGN.md`, `docs/ARCHITECTURE.md`, `PROJECT_STATUS.md`, `PLAN.md`, and `DECISIONS.md`.
- Updated pytest's configured import paths to include the repository root, fixing collection of the existing concurrency test's `scripts.*` import. Approval capabilities expire after 15 minutes and are single-use.
- Verification: targeted agent tests **8 passed**; full suite **36 passed in 0.20s** using plain `uv run --offline --cache-dir .cache/uv pytest -q`; `uv lock --check --offline --cache-dir .cache/uv` resolved **75 packages**. The first plain run before the path fix failed during collection, then passed after the correction. Later runs caught and fixed a token invalidation issue and added an independent check for missing cost evidence; the final full suite passes.
- Limits: in-memory checkpoint/token state is volatile and single-process; no authentication, durable database, real infrastructure tool, actual benchmark execution, production tracing, or representative candidate dataset. Optional LLM narrative is unverified and not authoritative.

## 2026-11-19 — Add a synthetic model-quality baseline

- Added `src/yieldops/evaluation/classification.py` with deterministic label parsing, accuracy, macro-F1, per-class accuracy, and confusion counts; added `scripts/evaluate_model_quality.py` to call the configured YieldOps API and save aggregate-only reports to `experiments/results/model_quality_synthetic.json` and `.md`.
- Added `datasets/synthetic/classification_quality_eval.jsonl`: 24 manually authored examples, balanced across four labels. Tests cover output parsing, invalid/ambiguous predictions, metrics, and input validation in `tests/unit/test_classification_evaluation.py`.
- Real local result for Qwen 0.5B 4-bit at temperature 0: 4/24 correct (accuracy 0.167; macro-F1 0.122), 2 invalid labels, 0 request errors. This fails to support a classification-use claim and is only a small synthetic smoke test.
- Updated `PROJECT_STATUS.md`, `PLAN.md`, `DECISIONS.md`, `README.md`, `docs/ARCHITECTURE.md`, `docs/DATASETS_AND_DATA_PROVENANCE.md`, `docs/ENGINEERING_GAPS.md`, `docs/EXPERIMENTS.md`, `docs/LEARNING_GUIDE_MILESTONES_2_3.md`, `docs/MODELS_AND_ML.md`, `docs/OPTIMIZATION_AND_EVALUATION.md`, `docs/TECH_STACK.md`, and the local learning package. No prompts or generated responses are stored in results.
- Verification: full suite → **28 passed in 0.17s**; lock check → **53 packages resolved**; CLI help and dataset balance/uniqueness check passed.

## 2026-11-19 — Run real local inference and concurrency study

- **Added/updated:** `experiments/configs/milestone_2_mlx_local.json`, `experiments/configs/milestone_4_concurrency.json`, `experiments/results/milestone_2_mlx_local_benchmark.json`, `experiments/results/milestone_2_mlx_local_benchmark.md`, `experiments/results/milestone_4_concurrency.json`, and `experiments/results/milestone_4_concurrency.md` record a 30-request real model baseline and 270-request concurrency comparison.
- **Updated:** `PROJECT_STATUS.md`, `PLAN.md`, `DECISIONS.md`, `README.md`, and docs covering architecture, inference, models, data provenance, metrics, experiments, evaluation, stack, engineering gaps, and the study guide now distinguish measured local inference from synthetic/estimated results.
- **No model weights or runtime cache** were copied into the study package or prepared for publication.
- **Verification:** 30/30 baseline requests and 270/270 concurrency-study requests succeeded; all baseline timing and token usage samples had measured provenance. Latest automated suite before documentation sync: 21 passed; lock check: 53 packages resolved. Full verification after documentation sync: `./.venv/bin/python -m pytest -q` → **21 passed in 0.19s**; `uv lock --check --offline --cache-dir .cache/uv` → **53 packages resolved**; both benchmark JSON artifacts parse successfully. The learning package and ZIP were refreshed; 90 files are included, with `.venv`, `.cache`, `*.egg-info`, and model weights excluded.
- **Key finding:** concurrency 4 reached median 11.160 requests/s versus 4.665 at concurrency 1 with median client P95 551.81 versus 311.89 ms; no default change because no SLO or quality gate exists.

## 2026-11-19 — Prepare a local model benchmark path

- Extended `run_workload` and its CLI to accept an explicit model ID and output-token limit for a compatible real model server.
- Added p50/p95/p99 samples for TTFT, TPOT, end-to-end latency, and output throughput, with per-metric timing provenance and separate token-count provenance. Client HTTP latency remains distinct.
- Added a mock-transport test for request model/limit forwarding and metric extraction; full suite: 20 passed.
- Documented a local MLX-LM experiment and its approval/loopback blockers across the project plan, status, decisions, README, model guide, and experiment notes.
- No runtime or model weights were installed/downloaded; no genuine inference measurements exist yet.

## 2026-11-17 — Local Milestones 2 and 3

### Inference and telemetry

- Added `InferenceBackend` protocol and optional streaming OpenAI-compatible adapter; kept the deterministic simulator as default.
- Updated schemas for separate timing/token provenance, nullable missing real usage counts, request status, output throughput, temperature, and top-p.
- Dispatched blocking backend calls through `asyncio.to_thread`; records failures with generic API errors and prompt-free telemetry.
- Added Prometheus-format `/metrics`, telemetry profile/anomaly/cost routes, and summary success/failure/provenance counts.
- Expanded the workload runner with mixed/classification/bursty patterns, deterministic seed, status/success reporting, and separate client/server percentile samples.
- Moved HTTPX into runtime dependencies and declared Pydantic directly. No ML or exporter package was added.

### Cost and workload intelligence

- Added grouped telemetry profiling with per-minute peaks, configurable per-model token-rate cost estimates, rolling median/MAD anomaly detection, and last-value/24-hour seasonal-naive forecast baselines.
- Added synthetic experiment config, 672-row generated hourly dataset, JSON results, Markdown reports, and scripts for experiment reproduction and the in-process API benchmark.
- Added tests for backend mock streaming/errors, profiles, price formulas, anomalies, forecast metrics, API routes/metrics, and workload transport behavior.

### Documentation and study package

- Updated status, 90-day plan, architecture decisions, README, architecture, model/hardware research, data provenance, inference/telemetry, metrics, experiment, optimization, technical stack, and engineering-gap documentation.
- Added `docs/LEARNING_GUIDE_MILESTONES_2_3.md` and refreshed local `learning_package/` and its index.

### Verification

- Full suite: 20 passed.
- Synthetic experiments: last-value vs seasonal-naive demand forecast and MAD vs mean/std anomaly baseline, all explicitly synthetic.
- Three TestClient trials x 100 requests: all successful; measured ASGI in-process path only. Backend timings remain simulated.
- Live socket workload could not run because sandbox denied loopback bind. No model execution, GPU benchmark, Prometheus service, or production cost was measured.

## ADR-033: Collect paired model outcomes before routing

**Status:** Accepted for offline evaluation.

Request both models for each task and require matching served model names, measured token counts and successful responses. Keep only task IDs and aggregate outcome fields in the study. Difficulty scores must be supplied independently. The collector is sequential and mock-tested; model revisions and live results require verification.

## ADR-034: Rank diagnostic associations conservatively

**Status:** Accepted.

Use supplied time-aligned signals to rank positive correlations with latency. Treat findings as hypotheses, preserve provenance and leave missing signals absent. Use allowlisted benchmark tools and conditional graph edges.

## ADR-035: Bound agent benchmark execution

**Status:** Accepted for local simulation.

Allow a fixed in-process simulator probe with at most 100 requests and four workers. Its timing cannot establish real model quality or GPU capacity. No shell or infrastructure access is granted.

## ADR-036: Offer PostgreSQL telemetry persistence

**Status:** Accepted for optional deployment.

Use Psycopg transactions and a schema version table. Serialize retention with an advisory transaction lock. Each operation opens a connection for simplicity; production pooling and migration operations remain necessary. SQLite remains available for local use.

## ADR-037: Provide a single-replica Kubernetes example

**Status:** Accepted for an optional deployment template.

Use a private ClusterIP service and one replica with a Recreate strategy for the initial deployment example. Readiness checks configured telemetry PostgreSQL connectivity and schema. Shared checkpoints are now available. Identity, network policy and cluster validation remain necessary before production use.

## ADR-038: Shared PostgreSQL agent checkpoints

**Status:** Accepted as an optional deployment path.

Store graph checkpoints and approval metadata in PostgreSQL. A dedicated session holds an advisory lock through checkpoint read, resume and result persistence. Preserve identical retries and reject conflicting decisions. Connection loss and failover require further operational testing.

## ADR-039: Shared fixed-window request budgets

Use an atomic PostgreSQL upsert and database time for shared limits. Require identical settings across replicas. Return 503 if shared storage fails and exempt health and readiness probes. Direct-client addressing requires careful proxy configuration.

## ADR-040: Read native serving metrics

Preserve vLLM label sets and missing values. Convert cache fractions to percentages only at the diagnostic boundary. Fixture provenance remains explicit. Validate metric names against the deployed server version.

## ADR-041: Gate matched quality evidence

Compare only matching model revisions, datasets and generation settings. Require explicit limits and opt-in for synthetic data. Withhold selection when quality or reliability fails.

## ADR-042: Connect matched evidence to agent review

Convert validated matched reports into typed candidate evidence. Require measured provenance and a model revision. Preserve synthetic dataset labels and explicit constraints.


## Container smoke test isolation

CI builds the runtime image and checks readiness and inference inside a container without host port bindings or persistent volumes. Cleanup uses the ID returned by Docker to avoid removing unrelated containers. Local substitute tests cover shell control flow while Docker execution remains pending.

## Matched general-purpose quality measurement

Use explicit task-specific correctness rules and count failed or unverified responses as incorrect. Report cost per correct task only with a supplied rate and at least one correct task. Reference overlap and exploratory thresholds require independent validation before production use.


## Separate strict and tolerant extraction scores

Keep strict JSON correctness as the gate. Report a separate score after removing a complete JSON code fence to diagnose formatting issues without concealing invalid output.

## Multi-task comparison

Require matching model, revision, dataset hash, prompt format and scoring rules. Check each task category and require a defined estimated cost reduction before selecting a candidate. Synthetic evidence requires explicit opt-in.

## Release verification

Compare the exact candidate against a SHA-256 manifest and check local links and common credential patterns. This is a basic hygiene check and does not replace a security review. Use SPDX license metadata for modern setuptools.


## Verify distribution and demo

Build and install the wheel from a temporary source copy so packaging checks leave the workspace clean. Run the portfolio demo in CI with temporary loopback services.

## Agent comparison gate

Require optional multi-task evidence to agree with the selected candidate and pass the deterministic comparison before approval. Compare cost per successful request with the corresponding estimate, keeping cost per correct task separate.

## Mounted credential inputs

Support explicit file paths for API credentials alongside existing environment inputs. Reject ambiguous configuration and redact file errors. Load at startup and document restart-based rotation.

The Kubernetes example mounts API principal credentials read-only. Restart pods to reload the credential file. Database DSNs remain Secret-backed environment values.

## Cost per priced success

Divide all priced spend by priced successes to account for failed work. Preserve unpriced counts and token provenance. No provider billing is inferred.

## Readiness dependency scope

Check configured shared storage tables for readiness. Keep liveness independent of database availability and avoid exposing connection errors.

## Alert rules

Keep example alert thresholds explicit and separate measured latency from simulated traffic. Test rules with synthetic series. Notification routing requires a separately configured Alertmanager.

## Cross-model comparison scope

Require explicit opt-in and matching declared hardware, serving engine, allocation and rate source for model comparisons. Keep declarations separate from independently verified evidence. No serving configuration is changed.

## Agent model comparison review

Require the selected model revision to match the comparison report for cross-model approval. Approval remains a recorded decision without infrastructure execution.

## Benchmark evidence provenance

Require a source reference for representative dataset declarations. Independently review that reference before relying on the results.

## GPU idle and utilization evidence

Keep idle time separate from unassigned allocation. Weight supplied utilization by GPU hours and report coverage. Caller sources remain unverified.

## Benchmark warmup

Exclude verified warmup requests from timing and quality metrics. Require matching warmup counts when comparing reports.

## Reproducible quantization

Keep derived weights outside release and study packages. The conversion script refuses existing destinations and disables Hub access.

## Interleaved trials

Interleave concurrency levels within each repetition and record the seed. Model variants still run separately and may experience order effects.

## Paired model trials

Alternate model trials in seeded reversed pairs. Record shared hardware contention and exclude warmups from measurements.

## Agent-run comparison boundary

Use isolated simulator instances with bounded request counts for agent demonstrations. Report configured synthetic latency separately from measured evidence. This avoids granting agents access to live infrastructure or treating a simulation as quality proof.

## Local benchmark boundary

Restrict the agent to operator-configured literal loopback endpoints, fixed synthetic prompts and bounded request counts. Require observed metrics to support selected candidate evidence. This tool never changes serving configuration.

## Agent trace and retry boundaries

Trace fixed role and outcome attributes without user content. Retry only optional narrative requests on transient failures, with three attempts and bounded backoff. Deterministic policy decisions remain independent.

## vLLM plan boundary

Generate argument vectors for manual review without launching infrastructure. Keep client concurrency distinct from scheduler sequence capacity and require explicit capability declarations.

## Benchmark metadata provenance

Record revision and hardware as operator declarations in the standalone runner. Do not infer an approval outcome from a standalone run. Refuse existing output files.

## Queue delay approximation

Use backlog divided by available service rate for a transparent FIFO fluid estimate. Preserve unbounded wait and missing budgets explicitly. Do not interpret the result as a measured latency percentile.

## Routing cost gates

Evaluate optional cost constraints using unrounded estimates. Preserve undefined fractional savings when the strong-model baseline costs zero.

## Paired endpoint studies

Use separate pre-running endpoints for distinct checkpoints. Keep the difficulty proxy and rate assumptions explicit. Fixed-order shared-host timing cannot establish production savings.

## Explicit release verification inputs

The release verifier now requires candidate and manifest paths. A clean checkout does not contain the separately generated release manifest or candidate directory, so implicit defaults produced a misleading failure.

## v0.1 documentation scope

Prepare a separate recruiter-facing copy. Retain the daily schedule because current tests and CI verify it. Archive selected learning guides and presentation notes locally while preserving the audited repository and learning package. Keep unsuccessful benchmark evidence alongside successful runs. Publishing requires explicit approval.

## v0.2 provider boundary

Use the existing synchronous backend contract with a native HTTP Messages adapter. Reserve an estimated maximum before each attempt and retain reservations for unknown outcomes. Limit models to explicitly priced IDs. The budget is process local and cannot guarantee provider billing across restarts or replicas.

## Structured validation

Use the Messages API output_config.format schema for synthetic structured requests and validate locally. Retain the original ledger across attempts. Response capture requires explicit opt in and private local storage.

## v0.3 — start with interpretable intent routing

Use BANKING77 for a bounded English intent task and reserve the official test split. Use TF-IDF logistic probabilities as the initial routing score, without claiming calibration. Select thresholds on development pairs only. Keep hardware and energy costs unmeasured and require explicit authorization for live calls. IncidentIQ refers to the independent RAG incident root-cause project.

## v0.3 — retain the zero-fallback result

The development-selected threshold was 0.0. Preserve the held-out result and avoid retuning on it. Any future adaptive policy needs a new development protocol and untouched evaluation data.
