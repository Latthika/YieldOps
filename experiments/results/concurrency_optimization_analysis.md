# Constrained Concurrency Analysis

This is an evidence audit of an existing measured sweep, not a production SLO decision.

Caller-supplied exploratory constraints: client P95 ≤ 600.00 ms;
accuracy ≥ 0.150; error rate ≤ 0.020.
Synthetic quality explicitly allowed: `True`.

| Candidate | Throughput req/s | Client P95 ms | Error rate | Quality evidence matches? | Feasible? |
|---|---:|---:|---:|:---:|:---:|
| concurrency-1 | 4.665 | 311.89 | 0.000 | no | no |
| concurrency-2 | 4.593 | 557.00 | 0.000 | no | no |
| concurrency-4 | 11.160 | 551.81 | 0.000 | no | no |

## Performance Pareto frontier

concurrency-1, concurrency-4

## Decision

No candidate selected. The optimizer withheld a quality-constrained recommendation.
- `concurrency-1`: quality evidence does not match candidate settings: max_output_tokens, temperature; quality metric provenance is missing or not measured; quality dataset provenance is missing or unknown
- `concurrency-2`: quality evidence does not match candidate settings: max_output_tokens, temperature, concurrency; quality metric provenance is missing or not measured; quality dataset provenance is missing or unknown
- `concurrency-4`: quality evidence does not match candidate settings: max_output_tokens, temperature, concurrency; quality metric provenance is missing or not measured; quality dataset provenance is missing or unknown

## Evidence limits

- A recommendation applies only to the measured model, hardware, workload, and benchmark settings.
- Quality evidence is used only when model and generation parameters match the candidate configuration.
- Synthetic quality evidence is diagnostic and requires explicit opt-in.
- No system configuration or infrastructure was changed.
