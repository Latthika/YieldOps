# YieldOps 90-Day Plan

Planning assumption: about two focused hours per day. The selected host is an Apple M4 MacBook Air (16 GB unified memory); it cannot produce NVIDIA/CUDA evidence.

| Days | Phase | Status |
|---|---|---|
| 1–10 | Environment and architecture | Complete: local environment, API simulator, contracts, telemetry store, generated workload, tests. |
| 11–25 | Inference and telemetry | Prototype complete with real local MLX inference. A local Prometheus/Grafana Compose profile and dashboard are configured; native scrape, Grafana query and Jaeger trace verification passed. Compose networking, browser rendering, GPU metrics, and production controls remain. |
| 26–40 | Cost and workload intelligence | Prototype complete on synthetic demand; validation on real workload/prices remains. |
| 41–55 | Optimization | Measured performance frontier and explicit-constraint report analyzer implemented. Recommendation withheld pending agreed SLOs and matched representative quality evidence. |
| 56–70 | Agent engineering | Five-role graph, deterministic tools, optional narrative-only model, human pause/review, durable SQLite checkpoint and idempotent approval retry are implemented. Same-host serialization and static reviewer identity checks are tested. Multi-host/Windows coordination, managed identity, arbitrary mid-node recovery, production tracing operations and representative evidence remain. |
| 71–82 | Production engineering | Local container template, optional Prometheus/Grafana profile, SQLite state, backup and restore utilities, static role-based API access, local rate limiting, and CI workflow are implemented. Image build and remote CI remain unverified. Managed identity and secrets, shared limits, off-host backups, container restore drill, and deployment remain. |
| 83–90 | Finalization | Evidence review, résumé bullets and daily schedule prepared. Production acceptance remains open. |

## Milestones 2–3 evidence

The full suite most recently returned **103 passed in 3.12s in an isolated locked environment**. Lock check resolved **87 packages**; Ruff lint and formatter pass. Role separation and reviewer identity checks pass. Native Prometheus, Grafana and Jaeger verification passed. Compose containers have not run. Pytest config includes the repository root for existing `scripts.*` imports.

A real Apple Metal model experiment uses MLX-LM 0.32.2 / MLX 0.33.0 with `mlx-community/Qwen2.5-0.5B-Instruct-4bit` (Apache-2.0; local weights only). Following one excluded warmup, 30/30 classification requests succeeded. Timing and server token usage were measured for all 30. Client P50/P95/P99: 233.87/372.29/414.39 ms; backend TTFT: 47.52/60.89/62.60 ms; TPOT: 8.35/12.31/12.46 ms; end-to-end: 231.68/369.94/411.79 ms. The latency run itself does not measure quality and is not a production-capacity result; a separate 24-example synthetic quality smoke test scored 0.167 accuracy and 0.122 macro-F1.

## Day 41–55: optimization experiment

A controlled comparison ran 3 trials of 30 identical seeded requests at concurrency 1, 2, and 4. All 270 requests succeeded. Median throughput: 4.665 / 4.593 / 11.160 requests/s. Median client P95 latency: 311.89 / 557.00 / 551.81 ms. Concurrency 4 had about 2.39× concurrency-1 throughput, with about 77% higher P95 latency; concurrency 2 did not improve throughput. See `experiments/results/milestone_4_concurrency.md`.

This evidence shows a workload tradeoff, not a universally best setting. A report analyzer now shows the throughput/P95 frontier and checks explicit caller limits. It withheld a recommendation because the available synthetic quality result has a mismatched generation config and incomplete provenance. Define an acceptable P95 latency SLO and representative quality gate before using any recommendation. Cost/savings remain unmeasured.

### Initial quality gate evidence

`datasets/synthetic/classification_quality_eval.jsonl` contains 24 manually authored synthetic requests, balanced across four labels. On the same small Qwen checkpoint with temperature 0, the local evaluator measured 4/24 correct (accuracy 0.167; macro-F1 0.122), with 2 invalid outputs and no request errors. This is a warning that successful inference and good latency do not imply useful model answers. The sample is too small and synthetic to generalize, but the score is low enough that this checkpoint should remain a serving integration smoke-test only, not a classification recommendation. The exact aggregate report is `experiments/results/model_quality_synthetic.{json,md}`; prompts and responses are excluded from the report.

## Learning workflow

Before each major feature, explain its design and concepts; implement a small vertical slice; run and report verification; update status, plan, changelog, decisions, technical docs, and the local learning package. Separate measured, simulated, estimated, and synthetic evidence in every report.

## Days 56–70: agent workflow vertical slice

Five fixed graph roles profile workload, diagnose supplied infrastructure signals, rank candidate evidence under explicit user constraints, independently verify the selected evidence, and pause for a human decision. `YIELDOPS_AGENT_CHECKPOINT_DB_PATH` enables single-host SQLite graph checkpoints, idempotent same-decision retries, and same-host process serialization through a POSIX file lock; the default remains in-memory. The graph never executes infrastructure changes, and benchmark evidence is caller-supplied rather than generated by the graph. See `docs/AGENT_DESIGN.md`; production-grade shared persistence, multi-host arbitration, reviewer identity, and tracing are still required.

## Days 71–82: production engineering start

Added a two-stage, non-root container image and a Compose service restricted to host loopback with read-only root storage, dropped capabilities, a health check, and a named SQLite data volume. Compose configures telemetry and agent checkpoint databases; image installs the agents extra. The host does not have Docker; only YAML parsing, source tests, API persistence, and lock consistency have been verified. Do not claim a successful image build until `docker compose config`, `docker compose up --build`, and the in-container health check pass on a Docker-enabled system. SQLite WAL requires a local filesystem and is not a multi-host database. See `docs/CONTAINER_DEPLOYMENT.md`, `docs/LEARNING_GUIDE_PERSISTENCE.md`, and `docs/LEARNING_GUIDE_AGENT_PERSISTENCE.md`.

## Remaining acceptance work

The offline routing study and five-case agent policy evaluation are implemented. Their inputs are synthetic. A measured routing experiment requires paired model outcomes, an independently evaluated difficulty estimator and agreed constraints. Container execution requires a Docker-enabled host. See `docs/DAILY_PLAN.md` for the 90-day schedule and `docs/RESUME_EVIDENCE.md` for three evidence-backed bullets.

The optional MLflow REST exporter passed a local MLflow 3.14.0 tracking-server check.

GPU-hour allocation estimates now accept supplied intervals and workload shares. Real allocation records and billing evidence remain pending.

Capacity scenarios now estimate GPU counts and backlog from supplied rates. Validate against measured serving behavior before capacity decisions.

A paired outcome collector and local recruiter release candidate are prepared. A real two-model study and approved publication remain pending.

The fitted forecast, task-quality metrics, MLflow server check, conditional agent routing and DCGM fixture reader are implemented. Live GPU and representative model evaluation remain open.

PostgreSQL telemetry passed a local concurrent retention test. Serving grid planning and measured GPU utilization constraints are implemented. GPU execution and production database operations remain unverified.

## Deployment and verification follow-up

The optional Kubernetes manifests and PostgreSQL image dependency are prepared. Local rendering and the 131-test PostgreSQL-enabled suite passed. An authorized cluster, Docker host, live GPU serving environment and representative evaluation data are still needed for the remaining acceptance work.

## Shared checkpoint follow-up

Shared PostgreSQL agent checkpointing passed local multi-instance approval and recovery tests. Validate multi-pod behavior, connection-loss recovery and shared rate limiting on an authorized deployment before scaling.

## Shared rate-limit follow-up

PostgreSQL-backed request budgets passed local concurrent tests. Validate proxy identity, failure recovery, load and multi-pod operation on an authorized cluster before scaling.

Native vLLM gauge ingestion and dashboard queries are fixture-tested. Validate them against an authorized live serving endpoint when available. The expanded daily schedule is in `docs/DAILY_PLAN.md`.

The matched local study confirms insufficient synthetic classification quality. Evaluate a stronger approved model and representative labels before recommending a configuration.


Container acceptance now has a CI job for Compose validation, image build and isolated smoke testing. The local host lacks Docker, so a Docker-enabled run and remote CI verification remain pending.

General-purpose task sweeps now measure extraction, summarization and question answering alongside timing. The local model completed 54 requests with zero tasks passing the exploratory rules. A representative evaluation and approved constraints remain necessary.


The prompt-format diagnostic found no strict task successes in either local format. Separate tolerant extraction scoring and a streaming comparison are recorded. Representative evaluation remains pending.

The multi-task decision gate is implemented and rejects the local candidates under exploratory quality and cost constraints. Representative data, rates and agreed limits remain pending.


The documented clean-copy setup and portfolio demo passed locally. CI now includes the demo and wheel smoke check. Remote execution remains pending.

The agent workflow can review multi-task comparison evidence before requesting approval. Representative data, rates and live deployment acceptance remain pending.

Mounted credential inputs are implemented locally. Managed identity and live secret-store rotation remain unverified.

Token cost estimates now expose source, period, coverage and cost per priced success. Real billing validation remains pending.

Shared storage readiness checks are implemented. Cluster probe behavior remains unverified.

Example alert rules pass local promtool tests and native scraping. Production thresholds and notification routing remain pending.
