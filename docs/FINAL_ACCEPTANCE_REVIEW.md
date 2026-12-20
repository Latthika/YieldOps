# Final acceptance review

YieldOps is a locally tested prototype. Production acceptance remains open. This review maps the master instructions to available evidence.

| Criterion | Evidence and state |
|---|---|
| 1. Inference pipeline | Simulator and live local MLX-LM requests verified. |
| 2. Telemetry | Measured client and server fields carry provenance. Simulator timings are labeled. |
| 3. Performance metrics | Request and model metrics, TTFT and TPOT are tested. |
| 4. Cost attribution | Token pricing and GPU allocation formulas tested with supplied rates. No invoice verification. |
| 5. Workload and forecasting | Synthetic characterization, holdout and capacity scenarios tested. No production validation. |
| 6. Baselines | Saved local MLX and simulator benchmarks include methodology and limitations. |
| 7. Optimization | Constraint filtering and Pareto analysis work on tested inputs. |
| 8. Agent coordination | Five-role LangGraph workflow and local checkpoint recovery tested. |
| 9. Recommendations | Decision gates withheld a recommendation on the live quality evidence. No measured savings established. |
| 10. Constraints | Quality, latency and cost gates tested with explicit inputs. Production limits are unapproved. |
| 11. Human approval | Durable approval and replay tested. No infrastructure execution tool is provided. |
| 12. Tests and CI | 229 local tests passed with isolated PostgreSQL in the final audit. CI workflow exists. Remote execution unverified. |
| 13. Docker | Dockerfile and Compose profiles supplied. Image build and container runtime unverified on this host. |
| 14. Documentation | Architecture, runbooks, provenance, learning guides and known gaps maintained locally. |
| 15. Reproducible demo | Clean-copy local demo and installed-wheel smoke previously passed. |

## Reading the evidence

The local Apple M4 concurrency study completed 270/270 requests. Median trial throughput was 4.665 requests/s at concurrency 1 and 11.160 at concurrency 4. Median trial client P95 rose from 311.89 to 551.81 ms. These synthetic, single-host measurements do not establish production capacity.

A matched MLX quality study completed 216 requests and scored 5/24 correct in each trial. The quality gate withheld selection. A separate synthetic routing calculation uses hypothetical rates and constructed outcomes. It does not establish actual savings. The synthetic ridge forecast had MAE 14.449 requests versus 8.381 for seasonal naive.

Native Prometheus, Grafana, Jaeger and MLflow checks passed locally. Example alert rules passed promtool tests. Kubernetes manifests rendered locally. Container networking, notification routing, cluster admission and failover remain unverified.

## Remaining work

- On an authorized Docker host, build the image, run Compose smoke checks and test backup and recovery.
- On an authorized cluster, validate admission, execution, identity, secret rotation and failover.
- Obtain representative labeled tasks, agreed quality and latency limits, and actual pricing or allocation records. Run paired benchmarks before recommending a policy.
- Verify NVIDIA/CUDA and live serving metrics on an authorized compatible host if GPU validation is required.
- Complete managed identity, off-host backups, deployment controls and alert notification routing before production use.
- Review and explicitly authorize any public release. No publication was performed in this review.

Cross-model report comparison supports explicit environment and rate matching. The latest paired 4-bit versus derived 2-bit MLX study completed 24 measured requests per variant after one excluded warmup each. Both scored zero strict task successes. Median trial P95 was 216.82 ms and 1521.11 ms respectively. The gate withheld selection. Shared hardware contention and a tiny synthetic dataset limit interpretation. See [experiments](EXPERIMENTS.md). The final audit PostgreSQL-enabled clean-install suite passed 229 tests.
