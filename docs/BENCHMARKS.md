# Benchmarks and reproducibility

Results cover specific local workloads. Timings depend on hardware, model, runtime and request boundaries. Cloud costs use reported tokens and published rates. No invoice or production savings were measured.

## Evidence and reproduction

- [Experiment configurations](../experiments/configs/) and [saved results](../experiments/results/) preserve successful and unsuccessful trials.
- [Synthetic datasets](../datasets/synthetic/) contain generated or hand-authored examples. The hourly series has 672 rows with a time-ordered 504/168 split. Seasonal-naive MAE was 8.381 versus 16.429 for last-value forecasting on that series.
- Run `uv run --locked --extra agents --extra tracing python -m scripts.run_portfolio_demo` for an offline demonstration using saved evidence and synthetic policy fixtures.
- Run `uv run --locked --extra agents python -m scripts.run_release_demo` for an isolated API and human-review demonstration. Both commands use temporary local services.
- See individual scripts' `--help` for live benchmark prerequisites. Live model execution requires separate access and authorization.

## Local MLX measurements

**The original concurrency result is unreliable as performance evidence until reproduced.** The 270-request synthetic run on an Apple M4 with 16 GB unified memory recorded these medians across three trials per setting.

| Concurrency | Requests/s | Client P95 |
| ---: | ---: | ---: |
| 1 | 4.67 | 311.89 ms |
| 2 | 4.59 | 557.00 ms |
| 4 | 11.16 | 551.81 ms |

Throughput stayed roughly flat from concurrency 1 to 2, then jumped at 4. The saved measurements do not explain that pattern. The separate quality evidence used different generation settings and cannot establish that quality held at the higher throughput. [Configuration](../experiments/configs/milestone_4_concurrency.json) · [Results](../experiments/results/milestone_4_concurrency.json) · [Quality evidence check](../experiments/results/concurrency_optimization_analysis.md)

A paired 4-bit versus derived 2-bit study completed 24 measured requests per variant with zero strict task successes. Median trial P95 was 216.82 and 1521.11 ms respectively. The gate withheld selection. Both servers shared the same host. See [paired evidence](../experiments/results/mlx_paired_decision.json) and [trial reports](../experiments/results/mlx_paired_baseline.json). These results do not establish GPU-server capacity or production quality.

## Claude integration smoke tests

Native Anthropic streaming and nonstreaming structured responses passed live validation with Claude Haiku 4.5. An earlier prompt-only nonstreaming response failed validation; its body was not retained, so the exact cause is unknown. The schema smoke requests each reported 189 input and 8 output tokens. Streaming took 1021.37 ms with 935.38 ms to first text; nonstreaming took 879.93 ms. The three requests had an estimated cost of $0.000574 at the documented rates. These are integration checks.

## BANKING77 intent study

BANKING77 is from PolyAI and is licensed under [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). Credit goes to Iñigo Casanueva, Tadas Temčinas, Daniela Gerz, Matthew Henderson and Ivan Vulić, [*Efficient Intent Detection with Dual Sentence Encoders*](https://aclanthology.org/2020.nlp4convai-1.5/), 2020. The [protocol](../experiments/quality_v03/protocol.json) pins the [upstream dataset revision](https://github.com/PolyAI-LDN/task-specific-datasets/tree/9d081458ff52e53cf7e848f414e6e9344e4e6696/banking_data). See the [dataset card](https://huggingface.co/datasets/PolyAI/banking77) for provenance and licensing.

YieldOps derived the evaluation results by normalizing text for deduplication and sample selection. It split the training file into 8,030 training and 1,969 development rows, excluded eight duplicate or overlapping test rows, and selected one example per class for each 77-example evaluation. The repository ships synthetic fixtures and derived evaluation reports. Raw BANKING77 CSVs and review worksheets are kept outside the repository.

| Held-out method | Correct | Macro-F1 | P95 latency |
| --- | ---: | ---: | ---: |
| Logistic regression | 71/77 | 0.900 | 0.184 ms |
| Claude Haiku 4.5 | 58/77 | 0.703 | 480.92 ms |
| Qwen 0.5B MLX | 21/77 | 0.208 | 81.31 ms |
| Routing replay | 71/77 | 0.900 | 0.184 ms |

The development-selected threshold was zero. Replay used classical predictions throughout with no fallback. It provided no benefit over always-classical. Claude had one invalid held-out output and Qwen had 20. All examples remain in the accuracy denominator. There were no transport failures.

Classical timing covers a single prediction after fitting and excludes calibration. LLM timing covers the client adapter and streamed response. Replay combines local and cloud timings when fallback occurs. The study made 154 authorized cloud requests, estimated at $0.107754. Replay estimates cloud charges only. Local hardware and energy costs are unmeasured.

### Confidence calibration and routing

The frozen protocol's `routing.local_policy` still says “no calibration fitted yet.” That line describes an earlier plan. The live study fitted isotonic regression on the classifier's maximum predicted probability and whether its top label was correct. It stored the mapped score as `confidence` and kept the original score as `raw_confidence`. [Protocol](../experiments/quality_v03/protocol.json#L42) · [Fitting and prediction code](../scripts/quality_live_analysis.py#L17)

| Stage | Rows | How the study used them |
| --- | ---: | --- |
| Classifier fitting | 8,030 | Fit TF-IDF and logistic regression on the training partition. |
| Calibrator fitting | 1,892 | Fit on the 1,969-row development partition after excluding the 77 scored development rows by normalized text ID. |
| Threshold selection | 77 | Compare candidate thresholds on paired development outcomes using calibrated confidence. Freeze the selected threshold before held-out scoring. |
| Held-out evaluation | 77 | Score one example per class from 3,072 eligible official test rows. The held-out reporting step refits the classifier and calibrator on the same training and calibration partitions. |

The audit rebuilt the splits from the hash-verified dataset and matched both scored samples to the saved fingerprints. All six pairs of partitions in the table had zero overlap by normalized text. The official test filter removed one duplicate and seven unique texts shared with the training or development corpus. The held-out sample was accessed before scoring to check hashes, overlap, class coverage and prompt feasibility. It supplied no rows to model fitting, calibration fitting or threshold selection. These checks cover exact normalized text and do not rule out paraphrases or other near duplicates. The scored development set also selected the threshold. [Split and overlap rules](../src/yieldops/evaluation/banking77.py#L50) · [Study sample preparation](../src/yieldops/evaluation/quality_live.py#L24) · [Threshold freeze](../scripts/quality_live.py#L125) · [Held-out report](../scripts/quality_live_report.py#L33) · [Saved split evidence](../experiments/quality_v03/results/live_preflight.json)

| Scored split | Examples | Raw ECE | Isotonic ECE |
| --- | ---: | ---: | ---: |
| Development | 77 | 0.293 | 0.068 |
| Held out | 77 | 0.270 | 0.042 |

Top-label expected calibration error (ECE) is the count-weighted mean of the absolute gap between mean confidence and observed correctness in each bin. The implementation uses ten equal-width confidence bins over [0, 1], includes 1.0 in the final bin, and skips empty bins. The audit recomputed all four ECE values from saved bin counts, accuracies and mean confidences. The held-out reduction is early evidence of better agreement between confidence and correctness on this sample. ECE depends on the binning and class mix, and 77 examples with one per class give limited support for broader conclusions. [ECE implementation](../src/yieldops/evaluation/quality_statistics.py#L56) · [Development diagnostics](../experiments/quality_v03/results/dev_calibration.json) · [Saved diagnostics for both splits](../experiments/quality_v03/results/live_review_v1.json)

Calibration changes confidence after the top label has been chosen. Classification correctness stayed at 67/77 on development and 71/77 on held-out data. The pairing code reads calibrated `confidence`, and replay sends a case to the cloud only if the classical outcome fails, its label is invalid, or confidence is below the threshold. At 0.0 there were zero fallbacks on either split. Replay therefore matched always-classical on predictions and estimated cloud cost. These results establish no accuracy, cost or routing benefit from the calibration step. [Pairing code](../src/yieldops/evaluation/quality_live.py#L66) · [Replay rule](../src/yieldops/evaluation/quality_routing.py#L116)

### Historical macro-F1 intervals

| Artifact | Classification |
| --- | --- |
| [Matched development evidence](../experiments/quality_v03/results/dev_matched_evidence.json) | **Invalid.** The classical and Qwen macro-F1 intervals and their paired difference interval all use the legacy bootstrap. |
| [Live review v1](../experiments/quality_v03/results/live_review_v1.json) | **Already withdrawn.** The historical file still contains four per-policy and six paired macro-F1 intervals on each split. |
| [Live review v2](../experiments/quality_v03/results/live_review_v2.json) | **Already withdrawn.** The amendment explicitly invalidates the live intervals and records null values for macro-F1 intervals on both splits. |

Ordinary resampling can omit a class from both truth and predictions. The fixed-label scorer gives that class zero for the draw while still counting it in the average. The resulting intervals reflect changes in class coverage and are invalid for the balanced study design. With one observed example per class, resampling within each class would repeatedly select the same example and cannot estimate within-class variability.

Macro-F1 point estimates score the full observed sample and remain valid descriptions of those predictions. The held-out table reports point estimates. The corrected report retains the live point metrics, per-class outcomes, confusion matrices and paired accuracy comparisons. The calibration and risk-coverage diagnostics are in v1. The [A1 reproduction](A1_MACRO_F1_INTERVAL_REPRODUCTION.md) records the artifact checks. The search found no additional valid or unverified macro-F1 intervals in the inspected result files.

Classical versus Claude had 14 classical-only and 1 Claude-only correct on held-out data. The paired accuracy difference was 16.88 percentage points, with an exploratory 95% bootstrap interval of 7.79–25.97 points. Exact two-sided McNemar p was 0.0009765625. These calculations assume independent, exchangeable pairs. One example per class cannot estimate within-class variation. The results do not establish general superiority or production savings.

To reproduce classical development scoring, run `uv run --locked --extra research python -m scripts.fetch_banking77` and `uv run --locked --extra research python -m scripts.run_quality_dev`. The fetch verifies pinned hashes. The local model runner requires the pinned cached MLX snapshot and a loopback server. The frozen runner retains its original reference to [the historical study entry point](V03_LIVE_RUN.md) to preserve the protocol fingerprint. The paid study requires explicit authorization and a persistent ledger. Do not rerun the completed study under its exhausted request allocation.

## Development follow-up

The offline B1 study compares nested logistic regression training budgets on
the historical development partition. Its follow-up Claude prompts and B2
pipeline are prepared for review. See the [evaluation instructions](B1_EVALUATION.md)
for protocol and release boundaries.
