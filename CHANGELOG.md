# Changelog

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
