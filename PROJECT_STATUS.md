# Project status

YieldOps v0.6.0 is the current release. The BANKING77 B2 evaluation is published, and the AWS staging validation is complete.

- B2 evaluated 2,995 held-out examples. Full-training logistic regression scored 87.95% accuracy, and zero-shot Claude Haiku 4.5 scored 77.23%. The paired difference was +10.72 percentage points with a 95% interval of +9.18 to +12.22. Offline reproduction covered 62 classical configurations and 185,690 predictions, with agreement across 604 deterministic fields. [Published B2 results and limitations](docs/BENCHMARKS.md#b2-held-out-intent-evaluation)
- AWS staging verified ECR delivery, a single EC2 host, Session Manager port forwarding, CloudWatch logs, authenticated simulated inference, and telemetry persistence across an operator-run service restart. Automatic cleanup failed. The operator fixed the alarm field lookup and verified manual teardown. The corrected automatic path has not been retested live. [AWS validation report](docs/AWS_STAGING_VALIDATION.md)
- The AWS test covered one simulated inference request. Load, GPU execution, and rollback remain untested on AWS.

## vLLM campaign

- Completed the real vLLM telemetry check, 36 benchmark windows, and 30 controlled detection trials on one NVIDIA T4. Offline reconstruction matched the recorded benchmark and detection summaries. [Results and limitations](docs/VLLM_T4_RESULTS.md)
- Live Prometheus and Grafana integration and production-load validation remain pending.
