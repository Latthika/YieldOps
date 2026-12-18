# Changelog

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
