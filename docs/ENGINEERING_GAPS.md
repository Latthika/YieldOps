# Engineering Gaps and Production Readiness

## What this milestone added

- Backend protocol plus deterministic simulator and optional OpenAI-compatible streaming adapter. Mock tests and live local MLX-LM inference are verified.
- Provenance-separated timing and token-count fields, optional true server usage counts, failure telemetry, model/workload labels, and output throughput when derivable.
- A local Prometheus text endpoint, prompt-free profiles, configurable estimated token pricing, rolling MAD anomaly detection, and synthetic forecast baselines.
- Controlled workload patterns and separate client/backend timing. TestClient and MockTransport cover local code paths.

## Remaining gaps

1. **Real model evaluation:** local Qwen 0.5B inference is verified. A 24-example synthetic quality check scored 0.167 accuracy and 0.122 macro-F1, which is poor and not representative. There is no labeled production workload, human review, or independent tokenizer validation.
2. **GPU hardware metrics:** no NVIDIA/CUDA device on this Mac. Apple Metal utilization has not been instrumented. Never publish fake GPU metrics.
3. **Remote benchmark:** no remote GPU server. A loopback Uvicorn socket benchmark was run locally, but it is a single-host experiment, not remote or production capacity evidence.
4. **Persistent telemetry and agent state:** optional local SQLite storage with bounded telemetry retention, durable graph checkpoints, hashed approval tokens, and a named Compose volume are implemented and restart-tested. Online snapshot and guarded restore utilities are implemented, including rollback on injected replacement failure. Docker operation, scheduled/off-host backups, container and off-host restore drills, encryption/key management, and managed multi-host storage remain.
5. **Observability:** `/metrics` is covered by API tests, and local Prometheus/Grafana Compose configuration plus a provisioned dashboard are implemented. Native Prometheus 3.17.0 verified authenticated scraping and all three dashboard queries against a temporary API. Native Grafana 13.4.0 verified provisioning and all three queries through its data source proxy. Native Jaeger 2.23.0 returned two spans from a temporary API. Compose networking, browser rendering and alerting remain unverified. Metrics are process-local.
6. **Cost:** caller-supplied token rates only. GPU-hour allocation estimates and hypothetical savings calculations are available. No provider invoice, tenant billing source or measured savings evidence is available.
7. **Forecast and anomaly validity:** only generated data and injected labels; no production baseline, confidence intervals, seasonal drift study, or user workload validation.
8. **Workload API:** a controlled local socket concurrency study is complete; prompts are synthetic and the sample is small. It does not establish production capacity or a recommended SLO.
9. **Operations/security:** static named bearer principals, route roles, reviewer identity matching, structured request logs, local container templates, and CI are implemented. The image and remote workflow remain unverified. Managed identity, tenant isolation, distributed quotas, TLS termination, managed secrets, rollout, container restore drills, and production deployment remain. Keep the service on loopback until deployment controls exist.
10. **Agents/optimization:** a deterministic saved-report analyzer computes a performance frontier and checks explicit constraints, withholding unsupported recommendations. The five-role workflow supports optional SQLite durable checkpoints, idempotent same-decision retries, and a POSIX per-thread lock tested with two spawned local processes. PostgreSQL checkpoints and session locks passed a two-instance local test. Multi-host failure behavior remains unverified. Arbitrary mid-node failure recovery, managed reviewer identity, production tracing operations and representative quality evidence remain. SQLite is single-host only.
11. **Rate limiting:** configurable in-process fixed-window limiting is available with a hard cap of 10,000 tracked client addresses. It is disabled by default in local `.env.example`; Compose supplies a starter 120-request/60-second setting. It uses direct client IP and does not coordinate across workers, identify users, or protect against distributed abuse; evicting an active address at capacity can reset its own window. A trusted proxy and shared limiter are needed for scaled deployment.

## Cautions

The model-server adapter forwards prompt content to the configured backend because that is required for inference. Telemetry retains neither prompt nor generated content; error responses are generic and error records retain only exception class. This is a data-minimization property, not an authentication or privacy guarantee.

Do not claim production model serving, GPU utilization/optimization, lower cost, or production readiness. A small model has been served locally for measured synthetic experiments. The five-role orchestration is an optional local prototype with in-memory state and no infrastructure mutation. Safe description: a tested FastAPI inference-monitoring prototype with a verified local compatible-backend path, deterministic simulation, prompt-free telemetry, synthetic workload-intelligence baselines, and a human-reviewed agent assessment workflow.

## Finalization additions

Offline paired routing and synthetic agent policy evaluation are implemented. Optional MLflow REST export passed a local MLflow 3.14.0 tracking-server check. The portfolio demo verifies local recovery with simulated inputs.

Kubernetes manifests render locally with kubectl. Cluster admission, image execution and recovery remain unverified. PostgreSQL telemetry passed local integration tests, while PostgreSQL agent checkpoints are available for shared state.

Optional PostgreSQL rate limiting passed local concurrent tests. Proxy and multi-pod behavior remain unverified.
