# Changelog

## v0.6.0

- Add measured vLLM 0.11.2 telemetry and a sanitized parser fixture from a single NVIDIA T4.
- Report 36 benchmark windows across 12 settings and 30 controlled detection trials, with verified aggregates, charts and limitations in [the results report](docs/VLLM_T4_RESULTS.md).
- Install the pinned Linux dependencies with pip hash verification and dependency resolution disabled. Use Triton attention as in the measured campaign. Preserve both pre-measurement amendments in the protocol.
- Align package and OpenAPI version metadata and the application lockfile at v0.6.0.

## v0.5.0

- Document the completed EC2 staging validation, including ECR delivery, scoped
  Session Manager access, CloudWatch logging, and telemetry persistence across
  an operator-run service restart. Record the failed automatic teardown and
  successful manual cleanup in the [AWS validation report](docs/AWS_STAGING_VALIDATION.md).
- Make the Terraform staging subnet Availability Zone configurable with
  `us-east-1d` as the default. Apply the deployment ownership tag to launch
  volumes. Update the staging instructions and example variables.
- Align the package, OpenAPI metadata, and dependency lockfile at v0.5.0.

- Reproduce all 62 frozen B2 fits and verify the paired results offline.
  Retain classical predictions in future private B2 reports. Add aggregate
  results, reproducible figures, and the held-out benchmark interpretation.
- Include the research dependencies in the Python CI checks so B2 regression
  tests run in the locked environment.

- Version the B2 protocol with the expanded 62-fit development curve, paired
  bootstrap and operational reporting. Add snapshot-bound recovery using the
  original ledger. Record the statistical specification in
  [B2 statistics](docs/B2_STATISTICS.md) and verify it with synthetic tests and
  the prespecified coverage study.

- Add the zero-shot-only B2 pre-data protocol, private plan materializer,
  exact-plan spending gates and two-model descriptive accuracy bound in
  `src/yieldops/evaluation/b2_protocol.py` and
  `scripts/prepare_b2_zero_shot.py`. Verify the gates with synthetic data in
  `tests/unit/test_b2_protocol.py`.

- Add offline BANKING77 lexical and learning-curve analysis, private Claude
  campaign rendering, and guarded B2 comparison and reporting. See
  [evaluation instructions](docs/B1_EVALUATION.md).

## v0.4.1

- Record the Linux AMD64 AWS provider checksum alongside macOS ARM64 for Terraform's read-only lockfile validation.
- License YieldOps source code under Apache 2.0 and retain separate
  BANKING77 attribution under CC BY 4.0.
- Align the Python package and OpenAPI metadata with the v0.4.1 release.
- Prepare the public README with reproducible simulated setup, evaluation
  limitations, BANKING77 attribution and AI assistance disclosure.
- Ignore AWS credential directories and the private workspace archive.
- Document the BANKING77 calibrator fit, split checks and saved calibration
  scores. Qualify the original MLX concurrency result pending reproduction.
- Disable legacy macro-F1 intervals in `quality_statistics.quality_intervals`.
  Existing paired accuracy intervals and classification point estimates are
  preserved. See the [A1 reproduction](docs/A1_MACRO_F1_INTERVAL_REPRODUCTION.md).
- Document the invalid historical development and live macro-F1 intervals.
  Make the development evidence script refuse an existing result before
  analysis and protect the final write with exclusive creation.
- Consolidate public technical documentation and document the release hygiene process. Preserve historical benchmark evidence and application behavior.

## v0.3.0

- Evaluate logistic regression, local Qwen and Claude Haiku on matched BANKING77 samples. The development-selected routing threshold used the classical model throughout.
- Correct uncertainty reporting after evaluation. The original macro-F1 intervals remain in the historical report and are invalidated in the corrected report.
- Preserve the negative routing result and the 154-request study ledger summary. See [benchmarks](docs/BENCHMARKS.md).

## v0.2.0

- Add native Anthropic streaming and nonstreaming inference, structured response validation, usage and cost telemetry, and experiment identifiers.
- Live smoke tests verified streaming and nonstreaming responses. See [benchmarks](docs/BENCHMARKS.md#claude-integration-smoke-tests) for measurement boundaries.

## v0.1.0

- Establish the inference API, simulated backend, telemetry, operational analysis, human review workflow and local deployment templates.
- Add automated testing, container smoke checks and Prometheus rule validation in CI.
