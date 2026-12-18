# Workload Intelligence, Cost, and Evaluation

## Implemented for Milestone 3

- `profile_telemetry` summarizes the bounded retained sample overall and by model/task category: request volume, per-minute traffic counts and peak, success/failure, known token counts, latency percentiles, and throughput when timestamps span a non-zero interval.
- `estimate_token_cost` calculates provider-style token charges from explicit, caller-supplied per-model input/output USD per 1,000 token rates. It reports priced/unpriced request counts and aggregates by model, workload category, and tenant. Results are always `estimated`.
- `detect_high_latency` uses a rolling prior-window median and median absolute deviation; it can be inspected at `GET /v1/telemetry/anomalies`.
- `forecasting/baselines.py` implements last-value and seasonal-naive baselines and MAE/RMSE. A deterministic experiment uses a time-aware split.

## Cost formulas and limits

For each priced request:

```text
estimated request cost = input_tokens / 1000 * configured_input_rate
                       + output_tokens / 1000 * configured_output_rate
```

Rates are supplied in the `POST /v1/telemetry/cost-estimate` request body and keyed by the stored model label. A request is unpriced when its rate or either token count is missing. Cost output includes the configured rate card so an estimate can be audited and recalculated. It does not infer cloud billing, GPU-hours, idle spend, or allocated infrastructure cost. No savings result is calculated.

## Anomaly and forecast evaluation

The anomaly experiment compares a rolling median/MAD detector with a rolling mean plus three standard deviations against injected synthetic outliers. Both returned precision and recall 1.0 on the simple synthetic set; that is a test of implementation behavior, not validated operational performance.

The forecast experiment uses 504 earlier synthetic hourly values for history and the next 168 values as holdout. The 24-hour seasonal-naive baseline beat the last-value baseline on MAE and RMSE in that generated series. No model is trained, no measured workload has been collected, and the result does not demonstrate capacity-planning utility.

## Storage decision

PostgreSQL was evaluated and not introduced. The current project is a single-process learning prototype, the retained 10,000-record sample is enough for endpoint demonstrations, and adding a database would create migration/service/credential work without improving the synthetic experiments. The tradeoff is explicit: restart loses records and workers do not share telemetry. Revisit PostgreSQL before long-running experiments, multi-worker service use, or historical production profiling.

## First real serving comparison

A controlled local experiment used the same seeded 30-request classification workload in three trials at each concurrency limit (1, 2, 4), totaling 270 successful local model requests. The median throughput values were 4.665, 4.593, and 11.160 requests/s; median client P95 latency was 311.89, 557.00, and 551.81 ms. Concurrency 4 produced about 2.39× the throughput of concurrency 1, with about 77% higher P95. Concurrency 2 was slower in throughput and had the highest median P95. See `experiments/results/milestone_4_concurrency.md` for details.

These are measurements for one Apple M4, one small 4-bit model, and a synthetic workload. There is no user-defined SLO or quality gate, so the experiment does not justify a default concurrency setting.

## Quality gate smoke test

The fixed synthetic label set has 24 balanced examples. The Qwen checkpoint returned 4 correct labels (accuracy 0.167; macro-F1 0.122), with two invalid label outputs. This is an aggregate diagnostic, not a representative quality benchmark. The result is a reason to withhold classification-use recommendations for this model. An optimization objective must include a minimum quality threshold alongside throughput/latency constraints; we have not selected a threshold because representative data and a target use case are missing.

## Not implemented

There is no search/optimization engine, candidate selection under quality constraints, GPU allocation policy, real billing data, or cost-saving claim. Agents remain reserved for the later agent-engineering milestone.
