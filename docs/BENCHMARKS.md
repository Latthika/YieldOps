# Benchmarks and reproducibility

Results cover specific local workloads. Timings depend on hardware, model, runtime and request boundaries. Cloud costs use reported tokens and published rates. No invoice or production savings were measured.

## Evidence and reproduction

- [Experiment configurations](../experiments/configs/) and [saved results](../experiments/results/) preserve successful and unsuccessful trials.
- [Synthetic datasets](../datasets/synthetic/) contain generated or hand-authored examples. The hourly series has 672 rows with a time-ordered 504/168 split. Seasonal-naive MAE was 8.381 versus 16.429 for last-value forecasting on that series.
- Run `uv run --locked --extra agents --extra tracing python -m scripts.run_portfolio_demo` for an offline demonstration using saved evidence and synthetic policy fixtures.
- Run `uv run --locked --extra agents python -m scripts.run_release_demo` for an isolated API and human-review demonstration. Both commands use temporary local services.
- See individual scripts' `--help` for live benchmark prerequisites. Live model execution requires separate access and authorization.

## Local MLX measurements

On an Apple M4 with 16 GB unified memory, a historical synthetic concurrency study completed 270 requests. Median throughput rose from 4.665 requests/s at concurrency 1 to 11.160 at concurrency 4. Median trial client P95 rose from 311.89 to 551.81 ms. See [the configuration](../experiments/configs/milestone_4_concurrency.json) and [results](../experiments/results/milestone_4_concurrency.json).

A paired 4-bit versus derived 2-bit study completed 24 measured requests per variant with zero strict task successes. Median trial P95 was 216.82 and 1521.11 ms respectively. The gate withheld selection. Both servers shared the same host. See [paired evidence](../experiments/results/mlx_paired_decision.json) and [trial reports](../experiments/results/mlx_paired_baseline.json). These results do not establish GPU-server capacity or production quality.

## Claude integration smoke tests

Native Anthropic streaming and nonstreaming structured responses passed live validation with Claude Haiku 4.5. An earlier prompt-only nonstreaming response failed validation; its body was not retained, so the exact cause is unknown. The schema smoke requests each reported 189 input and 8 output tokens. Streaming took 1021.37 ms with 935.38 ms to first text; nonstreaming took 879.93 ms. The three requests had an estimated cost of $0.000574 at the documented rates. These are integration checks.

## BANKING77 intent study

The [protocol](../experiments/quality_v03/protocol.json) pins the [PolyAI dataset](https://huggingface.co/datasets/PolyAI/banking77), CC BY 4.0. The [dataset source](https://github.com/PolyAI-LDN/task-specific-datasets) is attributed to Casanueva et al., *Efficient Intent Detection with Dual Sentence Encoders*. The training file was deduplicated and split deterministically into 8,030 training and 1,969 development rows. Eight duplicate or overlapping test rows were excluded. One example per class was selected for each 77-example evaluation sample.

| Held-out method | Correct | Macro-F1 | P95 latency |
| --- | ---: | ---: | ---: |
| Logistic regression | 71/77 | 0.900 | 0.184 ms |
| Claude Haiku 4.5 | 58/77 | 0.703 | 480.92 ms |
| Qwen 0.5B MLX | 21/77 | 0.208 | 81.31 ms |
| Routing replay | 71/77 | 0.900 | 0.184 ms |

The development-selected threshold was zero. Replay used classical predictions throughout with no fallback. It provided no benefit over always-classical. Claude had one invalid held-out output and Qwen had 20. All examples remain in the accuracy denominator. There were no transport failures.

Classical timing covers a single prediction after fitting and excludes calibration. LLM timing covers the client adapter and streamed response. Replay combines local and cloud timings when fallback occurs. The study made 154 authorized cloud requests, estimated at $0.107754. Replay estimates cloud charges only. Local hardware and energy costs are unmeasured.

The [corrected report](../experiments/quality_v03/results/live_review_v2.json) contains per-class outcomes, confusion matrices, calibration, risk-coverage and paired accuracy comparisons. The [historical report](../experiments/quality_v03/results/live_review_v1.json) retains invalid macro-F1 intervals. Ordinary bootstrap samples omit classes while the fixed-label scorer assigns zero to absent classes. Macro-F1 intervals are invalidated.

Classical versus Claude had 14 classical-only and 1 Claude-only correct on held-out data. The paired accuracy difference was 16.88 percentage points, with an exploratory 95% bootstrap interval of 7.79–25.97 points. Exact two-sided McNemar p was 0.0009765625. These calculations assume independent, exchangeable pairs. One example per class cannot estimate within-class variation. The results do not establish general superiority or production savings.

To reproduce classical development scoring, run `uv run --locked --extra research python -m scripts.fetch_banking77` and `uv run --locked --extra research python -m scripts.run_quality_dev`. The fetch verifies pinned hashes. The local model runner requires the pinned cached MLX snapshot and a loopback server. The frozen runner retains its original reference to [the historical study entry point](V03_LIVE_RUN.md) to preserve the protocol fingerprint. The paid study requires explicit authorization and a persistent ledger. Do not rerun the completed study under its exhausted request allocation.
