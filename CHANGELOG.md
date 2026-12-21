# Changelog

## 2026-12-19 — Classify workload patterns

- Added explainable steady, variable, bursty and insufficient-data classifications to workload profiles. Missing minute buckets are zero-filled within a bounded window.
- Full suite with PostgreSQL enabled passed 128 tests in 3.12s.

## 2026-12-19 — Add PostgreSQL and serving scenarios

- Added optional PostgreSQL telemetry storage, schema versioning and a concurrent retention integration test. PostgreSQL 16.2 passed the isolated test.
- Added a bounded serving configuration planner, measured GPU utilization constraints and routing savings estimates. No GPU or vLLM server was launched.
- Default suite passed 124 tests with one opt-in PostgreSQL test skipped in 3.13s. The separate PostgreSQL test passed. Ruff passed for 107 files; the lock resolved 90 packages.

## 2026-12-19 — Add bounded agent benchmark execution

- Added an optional in-process simulator benchmark tool with request and concurrency limits. The agent records measured execution overhead and simulated backend provenance separately.
- Full suite passed 121 tests in 3.03s. Ruff passed for 102 files.

## 2026-12-19 — Extend evaluation and diagnostics

- Added reference metrics and six synthetic task examples, a fitted demand regression and a saved holdout comparison. Seasonal naive outperformed regression.
- Verified MLflow 3.14.0 against a temporary real server. Added conditional agent routing, an allowlisted benchmark tool, ranked diagnostic hypotheses and a DCGM gauge reader.
- Full suite passed 119 tests in 3.09s. GPU hardware remains unverified.

## 2026-12-19 — Collect paired routing evidence and prepare release

- Added a paired model outcome collector that requires measured token and model evidence. Tests use mock responses.
- Prepared a local recruiter-facing release candidate excluding internal learning and audit files. Its 103 tests and local demo passed. No public changes were made.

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

## Unreleased — Kubernetes deployment example

- Added `deploy/kubernetes/` manifests, Kustomize configuration, deployment documentation and manifest tests.
- Updated `Dockerfile` to install the PostgreSQL extra and tested the readiness route against PostgreSQL.
- Regenerated the synthetic task-quality report with reference-shape metrics.
- Verification passed 131 tests with PostgreSQL enabled, Ruff lint and format checks on 111 files, and an offline lock check for 90 packages. kubectl 1.35.0 rendered the manifests. Docker and cluster execution remain unverified.

- Added readiness failure coverage and an isolated PostgreSQL service to CI. Remote CI remains unverified.

## Unreleased — shared agent checkpoints

- Added optional LangGraph PostgreSQL checkpointing, token records and session-level advisory locks for approvals.
- Configured the container, Kubernetes example and CI for shared checkpoints. Added integration tests and a study guide.
- Verified 133 tests with PostgreSQL enabled and a 92-package lock. Remote CI and cluster deployment remain unverified.

## Unreleased — shared request budgets

- Added optional PostgreSQL fixed-window rate limiting, fail-closed responses and probe exemptions.
- Configured the Kubernetes example to use shared rate-limit storage.
- Verified concurrent requests across two store instances and storage failure behavior. The full suite passed 135 tests with PostgreSQL enabled.

## Unreleased — benchmark reproducibility

The in-process benchmark detects host information, preserves API state and requires a new output path to save reports. Added a fresh three-trial synthetic smoke report and a state-restoration test.

Final verification passed 136 tests, Ruff checks on 117 files and the offline lock check.

## Unreleased — serving observability and portfolio

Added native vLLM metric parsing, diagnostic mapping, a Grafana dashboard, Prometheus fixtures, a portfolio report and screenshot. Expanded the daily study schedule.

- Added matched quality/latency sweep tooling, tests and local MLX results.

Verified all daily-plan test commands and recorded the current acceptance audit. Full suite passed 143 tests with PostgreSQL enabled.

Added matched-report validation and constraint-based recommendation gating. The live study was rejected for low quality under illustrative limits.

Final verification passed 145 tests with PostgreSQL enabled in the workspace and independently in both copies. The matched gate withheld all recommendations under illustrative constraints.

Native Grafana 13.4.0 rendered all three dashboard panels in headless Chrome with sustained synthetic traffic. Prometheus and Grafana queries returned data. The screenshot is `docs/grafana_dashboard.png` from the workspace root. Compose networking remains unverified.

Added a matched-report agent adapter and a local assessment CLI. Tests verify that low-quality evidence is rejected.

Final verification passed 147 tests with PostgreSQL enabled in the workspace and both copies. Ruff checked 134 Python files. The native Grafana screenshot shows populated synthetic panels.


## Container acceptance checks

- Updated `Dockerfile` to align the uv image version with CI.
- Added a container job to `.github/workflows/ci.yml` and `scripts/smoke_container.sh` for isolated runtime acceptance.
- Added `tests/unit/test_container_smoke.py` for cleanup and failure handling with a Docker substitute.
- Updated `docs/CONTAINER_DEPLOYMENT.md` with verification scope and commands. Real container execution remains unverified locally.

Verification passed 150 tests with PostgreSQL enabled, Ruff lint and formatting on 135 Python files, and the offline lock check with 92 packages.

## Matched general-purpose task sweep

Added `src/yieldops/evaluation/task_sweep.py`, `scripts/run_task_quality_sweep.py` and `tests/unit/test_task_sweep.py`. The evaluator records matched task outcomes and timings, with optional supplied-rate cost estimates. Added aggregate MLX reports and updated task-quality and dataset documentation.

Verification passed 156 tests with PostgreSQL enabled. Ruff passed on 138 Python files and the offline lock check resolved 92 packages.


## Prompt format investigation

Updated the task sweep with fixed prompt formats and separate fence-tolerant extraction scores. Added parser and prompt-format tests, updated the task-quality lesson and saved aggregate local comparison reports.

Verification passed 158 tests with PostgreSQL enabled, Ruff on 138 files and the offline lock check with 92 packages.

## Multi-task decision gate

Added `src/yieldops/optimizer/task_comparison.py`, `scripts/compare_task_sweeps.py` and unit tests. Recorded a fresh MLX sweep and withheld decision, and updated the task-quality learning guide.

Verification passed 163 tests with PostgreSQL enabled, Ruff on 141 files and the offline lock check with 92 packages.

## Release verification

Added a local SHA-256, link and basic credential-pattern verifier with tests. Updated license metadata to SPDX syntax. An offline wheel build and installed-wheel smoke passed.


## Clean setup verification

Added `scripts/verify_wheel.py` and CI steps for the isolated portfolio demo and installed wheel. Updated the portfolio runbook with clean-copy results.

## Agent multi-task review

Updated agent request, service, graph and API contracts to accept a bounded comparison tool. Added candidate agreement checks and positive/negative workflow tests. Updated agent learning notes.

Added an API integration test for mismatched multi-task reports.

Added an API integration test for multi-task evidence, persisted approval and replay after restart.

## Mounted credentials

Added file-backed API credential loading, validation and tests. Updated security and learning documentation.

Updated the Kubernetes example to mount API credentials as a read-only Secret file. Verified local Kustomize rendering.

## Token cost evidence

Updated cost schemas and attribution with pricing source, measurement period, token provenance and cost per priced success. Added a failure-spend test.

## Shared dependency readiness

Updated readiness checks and added tests for unavailable shared dependencies and live PostgreSQL table access.

## Prometheus alert rules

Added alert rules, synthetic promtool tests, Compose mounting and a CI verification step. Updated the native scrape verifier and learning documentation.

## Acceptance review

Consolidated the acceptance criteria and recorded remaining operational evidence in `docs/FINAL_ACCEPTANCE_REVIEW.md`. No application behavior changed. The local PostgreSQL-enabled suite passed 174 tests.

## Cross-model comparison

Updated task report comparison and sweep CLI metadata. Added tests for environment, rate and quality gates. The full PostgreSQL-enabled workspace suite passed 179 tests.

## Agent model comparison review

Updated agent comparison contracts, workflow and tests to support opt-in cross-model review and reject revision mismatches.

## Benchmark evidence provenance

Updated benchmark report provenance, dataset source validation and tests. Runs without verified responses report unknown model evidence.

## GPU idle and utilization evidence

Added optional sourced idle fractions and utilization to GPU cost estimates, measurement periods and validation tests.

## Portfolio benchmark review

Added saved benchmark review to the portfolio demo, a regression test and demonstration documentation.

## Live provenance verification

Added the live local provenance benchmark report and its constrained comparison decision.

## Study schedule verification

Replaced repetitive daily exercises with implementation-specific reading tasks, checks and learning objectives. Added interview evidence to the recruiter candidate.

## Schedule acceptance verification

Added daily schedule verification, regression tests and CI coverage. Included the schedule in the recruiter candidate to support its tests.

## Technical presentation

Added the interview presentation and linked it from the README.

## Quantization study

Added local quantization experiment reports and documented derivation, hashes, limitations and learning concepts.

## Benchmark warmup

Added verified warmup and matching warmup checks. Recorded a repeat local quantization comparison and regression tests.

## Reproducible quantization

Added local-only MLX checkpoint derivation, hash reporting and validation tests.

## Documentation reconciliation

Corrected stale storage and deployment descriptions and refreshed the acceptance review.

## Interleaved trials

Added seeded interleaved trial scheduling, recorded execution sequence and matching order checks. Saved local comparison reports and tests.

## Paired model trials

Added balanced paired-model trial scheduling, endpoint runner, tests and aggregate study reports.

## Acceptance review reconciliation

Updated the acceptance review and synchronized the study and release copies.

## Agent-run simulated comparison

Added typed simulator comparison settings, benchmark-node and API integration, and unit and API tests. Updated agent learning guidance. Full suite passed 206 tests with PostgreSQL.

## Opt-in local benchmark agent

Added a loopback-only benchmark tool, API and graph integration, evidence checks, tests and live MLX reports. Updated agent design and learning notes.

## Agent tracing and resilience

Updated graph nodes, API trace context and narrative retry handling. Added tracing integration and retry unit tests and updated agent guidance.

## vLLM configuration planning

Added the typed planner, CLI, example configuration, validation tests and learning notes.

## Portfolio demonstration update

Expanded the demo report and tests to show the local benchmark rejection and unexecuted vLLM plan. Updated presentation notes.

## Portfolio entry point

Rewrote the README for the current implementation and verified demo.

## Local benchmark reproduction

Added the standalone benchmark CLI, tests and a new aggregate live report. Documented metadata provenance and no-overwrite behavior.

## Queue congestion estimates

Added fluid queue delay, optional budget flags, API and unit tests, and learning guidance.

## Routing cost constraints

Added cost limits and unrounded decision calculations to routing evaluation, with tests and learning notes.

## Paired local routing

Added per-model endpoint selection, tests, local study configuration and measured aggregate outcomes.

## Final audit corrections

Require explicit candidate and manifest paths in the release verifier because its former defaults referred to files absent from a clean checkout. Correct stale acceptance-test counts and descriptions of reviewer authorization and the local routing study.

## v0.1 release preparation

Consolidated README and technical references, added `scripts/run_release_demo.py` and its integration test, and documented the proposed completion milestones in `docs/RELEASE_ROADMAP.md`. Archived selected learning guides outside the release copy. Existing application modules, benchmark inputs and results remain in the candidate.

Verified the v0.1 candidate from a clean locked installation with 230 passing tests and isolated PostgreSQL. Ruff, the study schedule check, both demos and the wheel smoke passed.

## v0.2 development

Added native Anthropic Messages transport, streaming API, provider usage and cost metadata, experiment filtering, Prometheus token and cost counters, offline tests, benchmark command and learning guide.

## Structured response investigation

Added schema configuration, strict Pydantic validation, sanitized diagnostics, optional private synthetic response capture and a guarded streaming resume path. Preserved the existing live ledger and report.

## v0.2 live smoke validation

Recorded the streaming smoke results and independent telemetry checks in the release review. Preserved the private capture and cumulative ledger locally.

Recorded the successful live nonstreaming schema smoke and separate one-use authorization. Updated the release review and architecture.

## Unreleased — v0.3 offline quality foundation

Added pinned BANKING77 ingestion, deterministic development splitting, a TF-IDF logistic baseline, paired quality and routing analysis, and a durable request reservation ledger. Added offline tests and the v0.3 protocol, dataset review, live approval plan and learning guide. Ran the existing cached Qwen 0.5B on a balanced development sample and preserved failed setup and strict-format results. No paid requests or new model downloads were made.

## Unreleased — v0.3 authorized study preparation

Added guarded staged execution, development-only calibration, paired bootstrap analysis, persistent spending reconciliation and private report generation. Preflight passed. Live calls remain pending the securely exported local credential.

## Unreleased — v0.3 live evaluation evidence

Added sanitized aggregate results for 154 authorized Haiku requests, paired held-out comparisons and spending reconciliation. The frozen zero-threshold policy made no fallback calls.

## v0.3.0 — representative intent evaluation

Added pinned BANKING77 evaluation, classical and LLM comparisons, development-only calibration, paired bootstrap analysis and guarded cloud request accounting. The 77-example held-out sample favored logistic regression. The selected zero-threshold routing replay matched classical predictions without fallback. See the evaluation review for limitations and estimated cloud expenditure.

## Unreleased — v0.3 audit finding

Documented the macro-F1 bootstrap limitation and paused release publication. Historical evaluation evidence remains unchanged.

## v0.3.0 statistical reporting amendment

Invalidated fixed-label macro-F1 bootstrap intervals, added paired accuracy intervals and exact McNemar counts, and preserved original results. Predictions and routing policy are unchanged.
