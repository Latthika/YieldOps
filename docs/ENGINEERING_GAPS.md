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
4. **Persistent telemetry:** memory-only, capped at 10,000 records, reset on restart, and not shared by worker processes. PostgreSQL is deferred pending a demonstrated need.
5. **Observability:** `/metrics` is tested in API tests, but no Prometheus scrape server, Grafana dashboard, alerting, or OpenTelemetry traces have been verified.
6. **Cost:** caller-supplied token rates only. No provider invoice, tenant billing source, actual GPU allocation, idle-cost method, or savings calculation exists.
7. **Forecast and anomaly validity:** only generated data and injected labels; no production baseline, confidence intervals, seasonal drift study, or user workload validation.
8. **Workload API:** a controlled local socket concurrency study is complete; prompts are synthetic and the sample is small. It does not establish production capacity or a recommended SLO.
9. **Operations/security:** no auth, rate limiting, quotas, TLS termination, secrets manager, deployment image, CI, rollout, or production runbook. The configured model endpoint should remain local/trusted until security controls exist.
10. **Agents/optimization:** not implemented by design; these belong to later plan milestones.

## Cautions

The model-server adapter forwards prompt content to the configured backend because that is required for inference. Telemetry retains neither prompt nor generated content; error responses are generic and error records retain only exception class. This is a data-minimization property, not an authentication or privacy guarantee.

Do not claim production model serving, GPU utilization/optimization, lower cost, production readiness, or agent orchestration. A small model has been served locally for measured synthetic experiments. Safe description: a tested FastAPI inference-monitoring prototype with a verified local compatible-backend path, deterministic simulation, prompt-free telemetry, and synthetic workload-intelligence baselines.
