# Project Status

**Updated:** 2026-12-19

## Current checkpoint

Milestones 2 and 3 are implemented as a tested learning prototype. The initial five-role agent workflow and local container/CI/security templates are implemented locally. Real local MLX-LM inference, a controlled concurrency experiment, and a synthetic fixed-label quality evaluation are complete. A deterministic report optimizer, optional fixed-window request limiter, and optional durable agent checkpoint/token persistence are implemented. The simulator remains the default. Public recruiter-facing updates were previously published to `main` at commit `b165de542ca6025404e02a7856016b921889591b`; this workspace has no `.git` metadata and current work remains local.

## Completed

- Typed inference backend, default simulator, streaming OpenAI-compatible adapter, prompt-free measured/simulated telemetry and Prometheus text endpoint.
- Workload generator with deterministic classifications, configurable model/sampling parameters, client and backend percentiles, and provenance accounting.
- Profiles, estimated caller-rate-card cost attribution, rolling MAD anomaly detection, synthetic forecasting baselines.
- Optional MLX-LM runtime and local Apache-2.0 `mlx-community/Qwen2.5-0.5B-Instruct-4bit` model on Apple M4. Model revision: `a5339a4131f135d0fdc6a5c8b5bbed2753bbe0f3`; runtime MLX 0.33.0 / MLX-LM 0.32.2. Model files remain in ignored local cache.
- Genuine local baseline: one excluded warmup followed by 30/30 successful classification requests; 30/30 timing and usage samples measured. Client P50/P95/P99 233.87/372.29/414.39 ms; TTFT 47.52/60.89/62.60 ms; TPOT 8.35/12.31/12.46 ms; backend end-to-end 231.68/369.94/411.79 ms; output tokens/sec 94.55/134.99/145.61.
- Controlled experiment: 3 trials × 30 requests at concurrency 1, 2, and 4 (270 total, 270 successful). Median throughput was 4.665, 4.593, and 11.160 requests/s; median client P95 was 311.89, 557.00, and 551.81 ms respectively. This single-host result supports a throughput/latency tradeoff only.
- Synthetic quality baseline: fixed balanced set of 24 labeled examples; 4/24 correct (accuracy 0.167, macro-F1 0.122), 2 invalid labels, 0 request errors. This exposes the 0.5B checkpoint as a poor classifier on this test; not representative real user quality evidence.
- Five-role agent graph: typed state and contracts, deterministic profiling/diagnosis/constraint evaluation/evidence review, optional narrative-only LLM, human interrupt/resume, and API endpoints. Approval does not execute an infrastructure change.
- Container template: two-stage Python 3.12 image, non-root runtime, image health check, and loopback-only Compose service with read-only filesystem and reduced Linux capabilities. Compose config parses; no Docker build/runtime verification is possible on this host.
- Optional persistent telemetry: SQLite store with versioned schema, WAL, full synchronous writes, bounded 10,000-row retention, and Compose named volume. The API uses `asyncio.to_thread` for store I/O and the integration suite verifies data survives closing/reopening the database.
- API access control: named bearer principals have inference, telemetry, metrics, optimizer, and reviewer roles. Approval requires the reviewer name to match the authenticated subject. A metrics-only key serves Prometheus and the legacy shared key grants all roles. Production requires a credential and disables interactive documentation. Static keys require restart for rotation and provide no external identity or tenant isolation.
- CI workflow: `.github/workflows/ci.yml` runs locked Python 3.12 setup, Ruff lint/format, lock validation, and tests on push/PR. All commands pass locally; GitHub has not run this local-only workflow.
- Optional observability stack: Compose `observability` profile pins Prometheus v3.17.0 and Grafana v13.4.0, Prometheus scrapes the API using the Compose service DNS name and a secret-backed bearer token, and Grafana provisions its data source and inference dashboard. Dashboard panels query request rate, failure rate, and backend latency p95. Native Prometheus 3.17.0 validated a local-path adaptation of the config, scraped the authenticated API, and returned data for all three dashboard queries. Native Grafana 13.4.0 provisioned the data source and three panels and returned data for all three queries through its data source proxy. Docker networking and browser rendering remain unverified.
- Optional OpenTelemetry tracing creates request and inference spans and propagates W3C context to compatible backends. A local HTTP receiver decoded the exported OTLP payload in tests. Native Jaeger 2.23.0 validated the explicit configuration and returned two spans with preserved trace context and no prompt. Compose runtime remains unverified.
- Structured request logs: JSON events include a generated request ID, method, path, status, timestamp, and duration. `X-Request-ID` is returned; no body, query, or authorization header is logged.
- Deterministic optimizer: computes a measured throughput/P95 Pareto frontier from saved reports, requires caller-supplied constraints, and accepts quality only when model/generation settings match. Current analysis withholds a recommendation because available quality evidence is synthetic, mismatched, and missing provenance. Exploratory thresholds are not approved SLOs.
- Optional request limiting: fixed-window ASGI middleware keyed by direct peer IP, with 429/Retry-After and `/health` exemption. Tracked state is capped at 10,000 addresses by removing expired windows and evicting the oldest active one at capacity. Disabled in local development; Compose supplies 120 requests / 60 seconds as a starter setting. It remains process-local and is not a distributed abuse-control layer; eviction can reset a client's window.
- Durable agent approvals: optional LangGraph SQLite checkpointer; pending state, token digest/expiry, in-progress decision, and completed response persist when `YIELDOPS_AGENT_CHECKPOINT_DB_PATH` is set. A per-thread POSIX advisory lock serializes validation, checkpoint inspection, graph resume, and result persistence for local processes sharing the database. Tests prove restart recovery, same-decision idempotent retry, changed-decision rejection, both previously documented failure recovery paths, and serialization across two spawned processes. The raw token is not stored. Multi-host behavior remains unverified.
- SQLite maintenance: `scripts/backup_sqlite.py` creates a consistent live snapshot; `scripts/restore_sqlite.py` restores a validated snapshot only after explicit stopped-service confirmation, preserves a rollback copy, removes stale WAL sidecars, and attempts recovery on replacement failure. WAL data, integrity, restore, rollback, and overwrite behavior are tested. A local application recovery drill now restores telemetry and a paused approval across API process restart. Scheduling, off-host copies, and container recovery remain.
- Current full suite: **103 passed in 3.12s in the isolated locked environment** with agents and tracing extras. Ruff lint passed on `src tests scripts`; format check reported **85 files already formatted**; lock check resolved **87 packages**. Docker build/runtime and browser rendering remain unverified. Backup and restore CLIs completed a temporary-database round trip and produced a rollback copy.

## Incomplete / pending

- Milestone 2 still lacks Compose network verification, browser rendering, GPU utilization, and production service controls. OpenTelemetry export is verified against a local test receiver.
- Milestone 3 remains synthetic: no representative production workload, real rate card or bill, or operational labels for anomaly/forecast validation.
- Day 41–55 has measured sweeps and report analysis; agreed SLO/quality targets, matched representative quality evidence, and a supported candidate recommendation remain. Do not use this checkpoint for a classification quality claim.
- Days 56–70 are in progress. Graph, API, optional SQLite checkpointing, idempotent approval retry, same-host subprocess arbitration, and static reviewer roles are tested. Arbitrary mid-node recovery, multi-host arbitration, managed identity, production tracing operations, and representative evidence remain.
- Days 71–82 production engineering remains in progress. Container build and GitHub Actions have not been executed remotely. SQLite is single-host, unencrypted by this app, and lacks off-host backup. Static role keys and local rate limiting are implemented. Managed identity, shared rate limits, and deployed service remain. Days 83–90 finalization remains.
- No NVIDIA GPU/CUDA or remote server evidence; quality has only a small synthetic evaluation.
- Current sandbox cannot access Apple Metal (`mlx_lm` reports no Metal device), so prior genuine local model reports are preserved but a fresh GPU-backed inference run could not be repeated here.
- No savings or production-capacity claim is supported. The only quality score is a small synthetic smoke-test result.

## Environment and provenance

Host: Apple M4 MacBook Air, 16 GB unified memory, macOS 15.6.1, ARM64, workspace Python 3.12.16. Docker and `nvidia-smi` are unavailable. The local model run used Apple Metal through MLX; it is not CUDA evidence. Backend timing and token counts in the real-model experiment came from the live model adapter. Earlier in-process/simulator results and generated datasets remain explicitly simulated/synthetic. No cloud resources were created and no deployment cost was incurred.

## Reports and learning

See `experiments/results/milestone_2_mlx_local_benchmark.{json,md}`, `experiments/results/milestone_4_concurrency.{json,md}`, and `experiments/results/model_quality_synthetic.{json,md}`. Study copy is in `learning_package/`; it remains local and excludes runtime/model caches. Agent workflow details and concepts are in `docs/AGENT_DESIGN.md`.

## Finalization work

- Added an offline paired model-routing study with explicit quality and latency constraints. On 40 constructed tasks, threshold routing and always-strong both scored 40/40. Estimated cost per correct task was $0.0008365 and $0.0018475 using hypothetical rates. This is synthetic and does not demonstrate actual savings.
- The agent policy evaluator passed five synthetic approval, rejection, and constraint-blocking cases. Fixture provenance fields are test inputs.
- Three evidence-backed résumé bullets and STAR explanations are in `docs/RESUME_EVIDENCE.md`. The 90-day task schedule is in `docs/DAILY_PLAN.md`.
- Final production acceptance remains open for Docker execution, representative quality/cost evidence, managed identity, distributed operation, GPU metrics, and any approved remote deployment. Kubernetes and MLflow remain deferred until a deployment or tracking need justifies them.

The local portfolio demo passed with 5/5 policy cases, a restored telemetry request and a rejected resumed approval. See `docs/PORTFOLIO_DEMO.md`. Cost-based candidate selection now rejects simulated cost evidence.

An optional MLflow REST exporter logs aggregate routing metrics to an explicitly selected server. Mock HTTP success and failure tests pass. A real MLflow server has not been verified.

The final acceptance review is recorded in `docs/FINAL_ACCEPTANCE_REVIEW.md`. The copied learning package also passed 89 tests with bytecode and pytest cache disabled.

GPU-hour allocation estimates now accept supplied, non-overlapping device intervals and workload shares. Unassigned cost is retained without assuming it is idle. No real GPU allocation or bill was available. See `docs/LEARNING_GUIDE_INFRASTRUCTURE_COST.md`.

The capacity endpoint estimates GPU counts and backlog from supplied demand and service rates. It assumes homogeneous GPUs and linear scaling. No GPU capacity measurement was available. See `docs/LEARNING_GUIDE_CAPACITY.md`.

Paired routing collection now rejects simulated outcomes, missing token counts and mismatched model names. Mock tests pass; a live two-model study remains pending. A separate local `release_candidate/` contains the recruiter-facing files and passed 103 tests in 2.99s and the demo. GitHub main was read at b165de542ca6025404e02a7856016b921889591b. Publication requires review and explicit approval of this new snapshot.

## Additional acceptance evidence

- General-purpose quality evaluation covers extraction, summarization, question answering and classification. A six-example synthetic simulator run returned zero overlap and invalid JSON. Live model quality remains unverified.
- A fitted ridge autoregression was compared with last-value and seasonal-naive forecasts on the 504/168 synthetic time split. MAE was 14.449, 16.429 and 8.381 requests respectively. Seasonal naive won.
- MLflow 3.14.0 ran locally in an isolated temporary environment. The exporter persisted nine metrics, four parameters and a finished run.
- The agent graph now conditionally skips benchmark review when no candidate qualifies. An allowlisted routing evaluation tool can check agreement with a proposed candidate. Optional time-aligned diagnostic signals produce ranked correlation hypotheses.
- A DCGM text reader handles supported GPU gauges and rejects invalid values. Fixture tests pass; live NVIDIA hardware remains unavailable.
- Full suite passed 119 tests in 3.09s. Ruff checked 100 Python files. No cloud resources or public changes were made.

A bounded simulator benchmark probe now runs through the agent review path when requested. It measures in-process overhead and cannot establish model quality or GPU capacity. The full suite passed 121 tests in 3.03s; Ruff checked 102 files.

## PostgreSQL and serving configuration verification

- Optional PostgreSQL telemetry storage is implemented with versioned schema, transactions and bounded retention. A real PostgreSQL 16.2 test passed concurrent inserts and reopen. The default suite skips the opt-in test without a dedicated DSN.
- Serving grid planning covers quantization, concurrency, batched tokens, context length and prefix caching using caller-declared capabilities. No vLLM server was launched.
- Candidate evaluation and independent review enforce optional measured GPU utilization limits. Routing reports estimated savings against the always-strong baseline.
- Full default suite passed 124 tests with one PostgreSQL test skipped in 3.13s. The PostgreSQL test passed separately in 0.15s. Ruff checked 107 files; lock check resolved 90 packages.

Workload profiles now classify retained minute buckets using configurable burst and variation thresholds, filling missing minutes with zero. The full suite with PostgreSQL enabled passed 128 tests in 3.12s, including API persistence. Ruff checked 109 files and the lock resolved 90 packages.

## Deployment verification

- Kubernetes deployment and ClusterIP service manifests include readiness and liveness probes, resource limits, and a non-root security context. Kustomize rendered successfully using kubectl 1.35.0. No cluster admission or deployment was performed.
- The image now includes the optional PostgreSQL dependency. PostgreSQL 16.2 integration verified API readiness and telemetry persistence. Full suite with PostgreSQL enabled passed **131 tests in 3.15s**. Ruff lint and formatting passed on 111 Python files. The offline lock check resolved 90 packages.
- Regenerated the six-example task-quality report against the simulator after adding reference-shape validation. All scores were zero. These are synthetic, simulated results.
- Docker execution, live GPU/vLLM measurements, representative paired quality and billing evidence, shared agent checkpoints and production deployment remain open.
- CI now configures a disposable PostgreSQL service and enables the integration test. Remote execution remains unverified.

## Shared agent checkpoint verification

Optional PostgreSQL checkpoints and approval records now support shared state across service instances. A local PostgreSQL 16.2 integration test verified restart, concurrent identical approvals, conflicting decisions and recovery after result-save failure. The Kubernetes example configures shared checkpoints and retains one replica pending cluster validation. The full suite passed 133 tests in 3.31s. The lock resolved 92 packages. Multi-host failure and failover behavior remain unverified.

Ruff passed on 113 Python files. The full PostgreSQL-enabled suite passed 133 tests in 3.31s.

## Shared rate limiting

Optional PostgreSQL request budgets now coordinate across instances using atomic updates and database time. Health and readiness probes bypass the limiter. Storage failures return 503. The full suite passed 135 tests in 3.29s with PostgreSQL enabled. Multi-pod deployment and trusted-proxy configuration remain unverified.

A fresh in-process simulator benchmark completed 300/300 requests over three trials. Throughput was 1060.6–1112.2 requests/s and client P95 was 0.941–1.093 ms. This excludes network and real model execution. See `experiments/results/current_inprocess_smoke.json`.

Final local verification passed 136 tests in 3.21s with PostgreSQL enabled. Ruff passed on 117 files and the lock resolved 92 packages.

## Observability and study deliverables

Added native vLLM gauge ingestion, agent signal mapping, a Grafana dashboard and Prometheus query fixtures. Promtool passed all five expressions. Captured a local portfolio demo screenshot and expanded the 90-day schedule with commands, technologies, files and learning checks. Live vLLM verification remains open.

The matched live MLX study completed 216/216 requests. All trials scored 5/24 correct. Median client P95 was 203.65, 261.28 and 285.60 ms at concurrency 1, 2 and 4 respectively. No quality-constrained recommendation is supported. The temporary servers were stopped.

The original master requirements and milestone instructions were audited against current files. GitHub main remains at `b165de542ca6025404e02a7856016b921889591b`. All 15 distinct daily-plan commands passed with local PostgreSQL and loopback access. Full suite passed 143 tests in 3.19s, Ruff checked 127 files, and the lock resolved 92 packages. Docker and NVIDIA tools are absent. No public changes were made.

The matched-sweep gate now compares the live reports with explicit quality, latency and error limits. The illustrative 0.8 quality gate rejected all candidates. No configuration change was made.

Final verification passed 145 tests with PostgreSQL enabled in the workspace and independently in both copies. The matched gate withheld all recommendations under illustrative constraints.

Native Grafana 13.4.0 rendered all three dashboard panels in headless Chrome with sustained synthetic traffic. Prometheus and Grafana queries returned data. The screenshot is `docs/grafana_dashboard.png` from the workspace root. Compose networking remains unverified.

Matched live reports can now be converted into agent evidence with explicit provenance checks. The agent rejects the saved low-quality candidate under the illustrative 0.8 accuracy gate.

Final verification passed 147 tests with PostgreSQL enabled in the workspace and both copies. Ruff checked 134 Python files. The native Grafana screenshot shows populated synthetic panels.


## Container acceptance follow-up

The CI workflow now includes Compose validation, image build and an isolated container smoke test. The script checks readiness, non-root execution, inference and telemetry, and cleans up its own container. Local tests cover script control flow with a Docker substitute. Docker is unavailable locally, so image build, real container execution and remote CI remain unverified.

Final PostgreSQL-enabled verification passed 150 tests. Ruff lint and formatting passed on 135 Python files. The offline lock check resolved 92 packages. Container smoke tests use a Docker substitute.

## Matched general-purpose task sweep

Added a bounded multi-task sweep with per-trial quality, timing and optional estimated cost per correct task. The cached MLX model completed 54/54 requests across concurrency 1, 2 and 4, but 0/54 met the exploratory correctness rules. No rate was supplied and cost per correct task is undefined. See `experiments/results/mlx_task_quality_sweep.md`. Representative quality and cost evidence remain pending.

PostgreSQL-enabled suite passed 156 tests. Ruff lint and format passed on 138 Python files. The offline lock check resolved 92 packages. The local MLX sweep completed 54 requests with zero qualifying tasks.


## Prompt format investigation

Compared direct and task-instruction prompts on cached MLX. Each completed 18 requests with zero strict task successes. A streaming comparison matched non-streaming output for one synthetic example. Added separate fence-tolerant extraction metrics, which also scored zero exact fields in the local comparison. No model or prompt recommendation follows.

Full PostgreSQL-enabled verification passed 158 tests. Ruff passed on 138 files and the offline lock check resolved 92 packages.

## Multi-task decision gate

Added deterministic baseline/candidate comparison with matching evidence, per-task quality, latency, error and estimated cost-reduction constraints. A fresh local sweep compared concurrency 1 and 4. Both scored zero qualifying tasks, and no hourly rate was supplied, so the gate withheld a recommendation. No infrastructure changed.

Full PostgreSQL-enabled verification passed 163 tests. Ruff passed on 141 Python files and the offline lock check resolved 92 packages. The provenance-aware decision rerun withheld selection.

## Release review and packaging

Compared the candidate against the current public main tree. No public files would be removed. Added a local manifest and hygiene verifier, and updated Python packaging metadata after a setuptools deprecation warning. An offline wheel build and installed-wheel simulator smoke test passed. Public publication remains unapproved.

Final verification passed 164 tests in the workspace and both copies with PostgreSQL enabled. Ruff passed on 143 files and the offline lock check resolved 92 packages.


## Clean setup verification

The minimal documented setup and portfolio demo passed from a clean local copy using cached dependencies. Added a repeatable isolated wheel smoke check and CI steps for the demo and wheel. Remote CI remains unverified.

Clean-copy minimal setup and demo passed. Full verification passed 164 tests in all three copies with PostgreSQL enabled. Ruff passed on 144 Python files.

## Agent multi-task evidence review

The assessment API and LangGraph now accept an optional typed multi-task comparison. The benchmark evaluator recomputes the decision and checks candidate agreement before a human approval interrupt. Tests cover rejection and a synthetic positive fixture. No infrastructure executor is provided.

Verification passed 166 tests in the workspace and both copies with PostgreSQL enabled. Ruff passed on 145 files and the offline lock check resolved 92 packages.

The assessment API integration test confirms mismatched task reports return HTTP 422 when the candidate reaches evidence review. The initial test omitted synthetic opt-in and correctly blocked the candidate earlier; the test now exercises the intended path.

Final verification passed 167 tests in all three copies with PostgreSQL enabled. Ruff passed on 146 files.

The multi-task assessment API passed a SQLite checkpoint restart and idempotent approval integration test using a constructed positive fixture. Approval records a decision without executing infrastructure changes.

Final verification passed 168 tests in the workspace and both copies with PostgreSQL enabled. Ruff passed on 146 files.

## Mounted credential files

The API can load legacy, named principal and metrics credentials from explicitly configured files at startup. Conflicting, missing, oversized or invalid files fail closed. Rotation requires a restart. Managed identity and live secret-store integration remain pending.

Full verification passed 171 tests in all three copies with PostgreSQL enabled. Ruff passed on 146 files.

The Kubernetes example now mounts the API principal JSON as a read-only Secret file. kubectl rendered the updated manifest. Cluster admission and rotation remain unverified.

## Token cost evidence

Token estimates now report pricing source, retained UTC time span, token provenance counts and cost per priced successful request including priced failure spend. This remains an estimate and excludes unpriced requests.

Final verification passed 172 tests in all three copies with PostgreSQL enabled. Ruff passed on 146 files.

## Shared dependency readiness

The readiness endpoint now checks configured PostgreSQL rate-limit and agent checkpoint tables alongside telemetry. Failures return a generic 503. Liveness remains independent. Local database checks are being verified.

Final verification passed 174 tests in the workspace and both copies with PostgreSQL enabled. Ruff passed on 146 files.

## Prometheus alert rules

Added example target availability, failure ratio and measured latency rules. Promtool validated all three and their synthetic rule tests. Native authenticated scraping passed with the updated config. Alert notifications and production thresholds remain unconfigured.

## Acceptance evidence review

The 15-criterion review distinguishes local verification from pending deployment and representative quality/cost evidence. The PostgreSQL-enabled workspace suite passed 174 tests. Public release remains unapproved.

## Cross-model comparison

Added opt-in cross-model report comparison with matched declared environment and rate sources. The full PostgreSQL-enabled workspace suite passed 179 tests. Live cross-model performance and savings remain unverified.

## Agent model comparison review

Cross-model comparisons now reach the agent approval gate with revision matching. The full workspace suite passed 181 tests with PostgreSQL. No live cross-model deployment was performed.

## Benchmark evidence provenance

Benchmark provenance now records verified response counts and rejects unsupported representative dataset declarations. The PostgreSQL-enabled workspace suite passed 184 tests.

## GPU idle and utilization evidence

GPU allocation estimates now distinguish sourced idle cost, unassigned cost and time-weighted utilization with evidence coverage. The PostgreSQL-enabled workspace suite passed 191 tests.

## Portfolio benchmark review

The portfolio demo now reviews saved local benchmark evidence and reports withheld recommendations. The demo passed and the PostgreSQL-enabled workspace suite passed 192 tests.

## Live provenance verification

The offline cached MLX provenance run verified 24/24 model responses. Strict task correctness was 0/24 and the comparison withheld selection.

## Study schedule verification

The 90-day study schedule now has specific code-reading exercises and targeted checks. All 45 distinct test files referenced by the schedule passed 161 tests with PostgreSQL enabled. A fresh recruiter copy installed from the offline cache and passed lint and the portfolio demo. Individual study completion remains unverified.

## Schedule acceptance verification

The updated candidate passed 194 tests with PostgreSQL in a fresh offline environment. A schedule verifier checks all 90 entries and file references. CI includes the verifier. Individual learning completion remains unverified.

## Technical presentation

Prepared a seven-minute technical presentation with links to measured evidence and outstanding acceptance work. Public release remains unapproved.

## Quantization study

An offline local 4-bit versus derived 2-bit MLX experiment completed 24 requests. Both variants scored zero strict task successes. The decision withheld selection. Timing is exploratory and no cost rate was supplied.

## Benchmark warmup

Warmup-controlled local quantization comparison completed 12 measured requests per variant. Both scored zero strict task successes. The gate withheld selection. Full PostgreSQL-enabled suite passed 196 tests.

## Reproducible quantization

The offline derivation script reproduced the recorded 2-bit checkpoint hashes in a temporary directory. Full suite passed 198 tests with PostgreSQL.

## Documentation reconciliation

Technical documentation now reflects optional PostgreSQL storage, live local quantization evidence and native dashboard verification. Docker, cluster and remote CI execution remain unverified.

## Interleaved trials

Seeded interleaved concurrency trials completed 24 measured requests per local variant. Both scored zero strict task successes. The full PostgreSQL-enabled workspace suite passed 200 tests. Cross-model order remains fixed.

## Paired model trials

A paired local MLX study alternated four rounds across two endpoints. Each variant completed 24 measured requests with zero strict successes. Both servers shared the Apple M4. The PostgreSQL-enabled suite passed 202 tests.

## Acceptance review reconciliation

Updated the acceptance review for the paired study. The full suite passed 202 tests with isolated PostgreSQL and the optional LangGraph driver. Docker and cluster execution remain unverified.

## Agent-run simulated comparison

The benchmark node and assessment API can compare bounded baseline and candidate simulator settings. The result is informational and cannot establish quality or capacity. Full PostgreSQL-enabled suite passed 206 tests. Docker, cluster and representative evidence remain unverified.

## Opt-in local benchmark agent

The benchmark node can execute bounded fixed synthetic classification requests against an operator-configured loopback server. A live MLX gate run completed eight requests, with two correct, and blocked approval. Full PostgreSQL-enabled suite passed 212 tests. Representative quality and cost evidence and deployment verification remain pending.

## Agent tracing and resilience

Graph nodes now emit prompt-free OpenTelemetry spans within API request traces. Narrative requests retry selected transient failures up to three times. Full PostgreSQL and tracing suite passed 215 tests. External deployment and representative evaluation remain pending.

## vLLM configuration planning

Added a reviewable argument-vector planner for selected serving candidates, with pinned revisions and capability checks. The CLI example and full suite passed 218 tests with PostgreSQL and tracing. vLLM execution remains unverified.

## Portfolio demonstration update

The demo now summarizes the saved local agent gate and prints an illustrative vLLM plan. The loopback recovery demo passed. Full PostgreSQL-enabled suite passed 219 tests.

## Portfolio entry point

Refreshed the README with current capabilities, setup, measured evidence and limitations. The expanded demo passed and the PostgreSQL-enabled suite passed 219 tests.

## Reproducible local benchmark runner

Added a CLI for bounded local benchmark reproduction with declared revision and environment metadata. A live cached MLX run completed eight requests with two correct. The PostgreSQL-enabled suite passed 221 tests.

## Queue congestion estimates

Capacity scenarios now estimate end-of-interval FIFO virtual wait and optionally flag a supplied delay budget. Zero service with backlog is unbounded. Full PostgreSQL-enabled suite passed 225 tests. The estimate requires real service-rate validation.

## Routing cost constraints

Routing policy evaluation now supports explicit estimated cost-per-correct-task and reduction limits. A zero-cost baseline cannot establish fractional savings. Full PostgreSQL-enabled suite passed 227 tests.

## Paired local routing

The collector now supports separate model endpoints. A live local study paired 24 synthetic tasks across 2-bit and 4-bit Qwen checkpoints. No policy met the illustrative quality threshold. Rates and difficulty are hypothetical. Full suite passed 229 tests with PostgreSQL.

## Final release audit

The clean-install audit passed 229 tests with isolated PostgreSQL, Ruff lint and formatting, the portfolio demo, and an installed-wheel smoke test. Docker, NVIDIA/CUDA and cluster execution remain unverified. No public release was authorized. See the workspace's separate release audit report for the candidate comparison and limitations.

## v0.1 release preparation

The separate release candidate consolidates the README and includes a simulated request-to-review demonstration. The audited local implementation and learning package remain preserved. External runtime and production validation remain pending. See [the completion roadmap](docs/RELEASE_ROADMAP.md). Publication requires owner approval.

The v0.1 candidate clean-install verification passed 230 tests with isolated PostgreSQL, Ruff checks, the daily-plan check, both local demos and the installed-wheel smoke test. Docker and GPU runtime acceptance remain pending.

## v0.2 cloud inference milestone

Native Anthropic transport, experiment labels, usage estimates and a process local spending guard are implemented on the milestone branch. Offline verification is recorded in the release review. Live benchmark and provider billing validation await model and cap approval.

Offline verification passed 248 tests with isolated PostgreSQL, plus Ruff lint and formatting and the lockfile check. Provider responses were mocked. No live cloud requests or provider billing measurements have been made. Live validation requires approval of a model and spending cap.

## Structured response investigation

The first live request returned measured telemetry and end_turn, but the benchmark rejected the response. Its text was not retained. The benchmark now requests a schema and validates it with Pydantic, with sanitized diagnostics. One request remains under the existing ledger. Live streaming and structured schema validation remain pending approval.

## v0.2 live smoke validation

The streaming structured request passed on Claude Haiku 4.5. Both approved attempts are consumed. The streaming request reported 189 input tokens, 8 output tokens, 935.38 ms TTFT and 1021.37 ms total latency. Combined estimated cost was $0.000345. See [release review](docs/V0_2_RELEASE_REVIEW.md). Nonstreaming schema compliance remains unverified live.

The separately authorized nonstreaming schema smoke passed with 189 input tokens, 8 output tokens and 879.93 ms latency. Total estimated expenditure across three requests is $0.000574. Both authorizations are consumed.

## v0.3 offline milestone

The pinned BANKING77 development split and E0/E1 baseline are implemented. Paired routing analysis and durable request reservations have offline tests. E2 was measured on a balanced 77-example development sample. E3, E4 and E5 measured routing remain pending. No paid calls or new model downloads were made. The official test split remains unscored. See docs/V03_PROTOCOL.md and docs/V03_LIVE_PLAN.md for gates and approval boundaries.

E2 achieved 15/77 correct on the balanced development sample. E1 achieved 67/77 on the same examples. Failed endpoint, model lookup and strict-format runs are preserved. The official test remains unscored.

The v0.3 live study is authorized for 154 requests and $0.82, but the execution environment lacks the Anthropic key. Preflight and development calibration passed. No paid requests have been sent. Run the guarded study locally using docs/V03_LIVE_RUN.md.

Full offline verification for the guarded live runner passed 287 tests with temporary PostgreSQL. Ruff lint, formatting and lock checks passed. The live study remains unexecuted due to the missing key. See docs/V03_EVALUATION_REVIEW.md.

## v0.3 live evaluation completed

The authorized 154-request study completed with estimated cost $0.107754 and no uncertain entries. The frozen threshold was 0.0, with no fallbacks. See docs/V03_EVALUATION_REVIEW.md and the sanitized aggregate report. Publication and deployment remain pending.

## v0.3 release audit blocked

The observed scores and split integrity checks passed. The fixed-label macro-F1 bootstrap intervals are severely biased by missing classes in the one-example-per-class sample. Publication is paused pending review. No additional paid calls were made.

The post-evaluation statistical amendment is complete. Original macro-F1 intervals are invalidated and preserved. Release verification is pending.
