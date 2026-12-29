# Project status

YieldOps v0.5.0 is the current release. The BANKING77 B2 evaluation is published, and the AWS staging validation is complete.

- B2 evaluated 2,995 held-out examples. Full-training logistic regression scored 87.95% accuracy, and zero-shot Claude Haiku 4.5 scored 77.23%. The paired difference was +10.72 percentage points with a 95% interval of +9.18 to +12.22. Offline reproduction covered 62 classical configurations and 185,690 predictions, with agreement across 604 deterministic fields. [Published B2 results and limitations](docs/BENCHMARKS.md#b2-held-out-intent-evaluation)
- AWS staging verified ECR delivery, a single EC2 host, Session Manager port forwarding, CloudWatch logs, authenticated simulated inference, and telemetry persistence across an operator-run service restart. Automatic cleanup failed. The operator fixed the alarm field lookup and verified manual teardown. The corrected automatic path has not been retested live. [AWS validation report](docs/AWS_STAGING_VALIDATION.md)
- The AWS test covered one simulated inference request. Load, GPU execution, and rollback remain untested on AWS.

## Possible future work

- Real vLLM telemetry.
- A controlled NVIDIA GPU benchmark.

## vLLM campaign preparation

The single-T4 campaign has a dated Linux dependency lock and mock coverage for resumable setup, startup retry, telemetry settling, and detection threshold freezing. GPU compatibility, real metric agreement, and all benchmark and detection outcomes await an approved live smoke test. See the [campaign protocol](docs/VLLM_T4_CAMPAIGN.md).
