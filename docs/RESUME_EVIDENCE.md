# YieldOps résumé and interview evidence

## Résumé bullets

- Built a FastAPI inference telemetry platform with a streaming model adapter, provenance-aware latency and token metrics, and a deterministic simulator. Verified 30/30 requests against a local MLX-LM model.
- Designed a controlled local inference experiment across concurrency levels 1, 2, and 4. All 270 requests succeeded, with concurrency 4 reaching 11.160 requests/s versus 4.665 at concurrency 1 while median trial P95 latency rose from 311.89 to 551.81 ms.
- Implemented reproducible forecasting and anomaly baselines for synthetic workload data. A 24-hour seasonal forecast reduced MAE from 16.429 to 8.381 requests against the last-value baseline on a 168-hour holdout.

## Interview explanations

### 1. Inference telemetry

**Situation** — Operators need to distinguish real inference measurements from simulated values. **Task** — Build a consistent API and telemetry boundary. **Action** — Implemented a backend protocol, streaming adapter, simulator and provenance-aware metadata. **Result** — The local MLX-LM run completed 30 of 30 requests after an excluded warmup. This measures serving integration and timing, and does not establish answer quality.

Evidence — `src/yieldops/inference/`, `src/yieldops/common/schemas.py`, `experiments/results/milestone_2_mlx_local_benchmark.json`, `experiments/configs/milestone_2_mlx_local.json`.

### 2. Concurrency study

**Situation** — More concurrent requests can change both throughput and tail latency. **Task** — Measure the tradeoff under controlled conditions. **Action** — Ran three trials of 30 synthetic classification requests at each concurrency level on one Apple Silicon host. **Result** — The reported medians show higher throughput and higher P95 at concurrency 4. No production capacity, quality improvement or cost saving was established.

Evidence — `experiments/results/milestone_4_concurrency.json`, `experiments/results/milestone_4_concurrency.md`, `experiments/configs/milestone_4_concurrency.json`.

### 3. Forecast evaluation

**Situation** — Capacity planning needs a demand forecast with an interpretable baseline. **Task** — Evaluate a seasonal method without leaking future observations. **Action** — Used a time-ordered 504-hour training period and 168-hour holdout from generated demand, then compared seasonal-naive and last-value forecasts. **Result** — Holdout MAE was 8.381 versus 16.429 requests. This result applies to the synthetic series and needs validation on real demand.

Evidence — `datasets/synthetic/workload_demand_hourly.csv`, `experiments/configs/milestone_3_baselines.json`, `experiments/results/milestone_3_baselines.json`, `experiments/results/milestone_3_baselines.md`.

## v0.3 intent evaluation

- Built a reproducible, matched BANKING77 evaluation across classical ML, local Qwen and cloud Claude, with development-only threshold selection and paired uncertainty estimates.
- On a balanced 77-example held-out sample, logistic regression scored 71/77, Claude 58/77 and Qwen 21/77. The selected policy used no cloud fallback and matched the classical baseline. This small sample does not establish broader superiority or operational savings.

Evidence — [evaluation review](V03_EVALUATION_REVIEW.md), [corrected results](../experiments/quality_v03/results/live_review_v2.json), and [protocol](../experiments/quality_v03/protocol.json).

Use the observed counts as task-specific descriptive evidence. The macro-F1 bootstrap intervals were flagged in the audit and should not be cited as confidence bounds. The reporting amendment preserves the original findings.

The [statistical amendment](V03_STATISTICAL_AMENDMENT.md) provides corrected paired accuracy reporting. Original macro-F1 bootstrap intervals are invalid and retained only for historical audit.
