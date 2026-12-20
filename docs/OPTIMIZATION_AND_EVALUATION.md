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

## Report-driven concurrency analysis

`src/yieldops/optimizer/concurrency.py` and `scripts/analyze_concurrency_sweep.py` now compute a Pareto frontier from saved measured concurrency reports and optionally assess feasibility against explicit caller-supplied P95, quality, and error constraints. They do not launch workloads or change runtime settings. Quality evidence must match the candidate's model and generation settings; synthetic quality requires an explicit opt-in.

On the currently saved concurrency sweep, the analyzer retained concurrency 1 and 4 on the throughput/P95 frontier. With exploratory limits of 600 ms P95, 0.15 accuracy, and 0.02 error rate, it withheld a recommendation: the only quality artifact is synthetic and uses different generation settings (temperature 0/max tokens 12 vs temperature 0.2/max tokens 32), and its provenance is insufficient for a reliable match. Those limits were a CLI demonstration, not user-approved SLOs. See `experiments/results/concurrency_optimization_analysis.md`.

## Storage decision

The default in-memory store retains a bounded sample and loses it on restart. Optional SQLite persistence supports same-host use. Optional PostgreSQL stores support shared telemetry, agent checkpoints and rate limits. Local integration tests cover concurrent operations and reopen behavior. Production failover and managed database operations remain unverified.

## First real serving comparison

A controlled local experiment used the same seeded 30-request classification workload in three trials at each concurrency limit (1, 2, 4), totaling 270 successful local model requests. The median throughput values were 4.665, 4.593, and 11.160 requests/s; median client P95 latency was 311.89, 557.00, and 551.81 ms. Concurrency 4 produced about 2.39× the throughput of concurrency 1, with about 77% higher P95. Concurrency 2 was slower in throughput and had the highest median P95. See `experiments/results/milestone_4_concurrency.md` for details.

These are measurements for one Apple M4, one small 4-bit model, and a synthetic workload. There is no user-defined SLO or quality gate, so the experiment does not justify a default concurrency setting.

## Quality gate smoke test

The fixed synthetic label set has 24 balanced examples. The Qwen checkpoint returned 4 correct labels (accuracy 0.167; macro-F1 0.122), with two invalid label outputs. This is an aggregate diagnostic, not a representative quality benchmark. The result is a reason to withhold classification-use recommendations for this model. An optimization objective must include a minimum quality threshold alongside throughput/latency constraints; we have not selected a threshold because representative data and a target use case are missing.

## Operational limits

The serving grid enumerates compatible caller-declared configurations. Report analyzers compare evidence and the agent workflow can review a comparison before requesting approval. Infrastructure changes, live GPU allocation, real billing integration and verified savings remain outside the implemented execution path.
# Infrastructure cost allocation

An optional endpoint estimates GPU-hour costs from supplied non-overlapping intervals, rates and workload shares. Unassigned cost is retained separately. See `src/yieldops/cost/infrastructure.py` for the allocation formula. These estimates do not verify bills or identify idle time without additional evidence.

## Token cost evidence

The token estimate includes the supplied pricing source, the UTC span of retained records, and token provenance counts for priced requests. Cost per successful request divides all priced spend, including priced failures, by the number of priced successes. Unpriced requests are excluded, so this is a partial estimate when counts are missing. A missing source or time span remains unknown. This is not a provider invoice.

## Cross-model comparison

The optional `--compare-models` mode in `scripts/compare_task_sweeps.py` compares distinct model reports with matching workload, generation settings, warmup count, concurrency and operator-declared hardware, serving engine and allocation. A supplied hourly rate also requires a matching source. The same quality, latency, error and estimated cost gates apply. The comparison does not deploy models or independently attest to hardware or prices. A local comparison of 4-bit and derived 2-bit weights completed with zero strict task successes in both variants. It supports no recommendation or savings claim. See the [experiment report](EXPERIMENTS.md).

Infrastructure cost estimates optionally include sourced idle fractions and time-weighted utilization. Coverage is reported for each. Unassigned cost remains separate from evidenced idle cost. See the infrastructure cost learning guide.
