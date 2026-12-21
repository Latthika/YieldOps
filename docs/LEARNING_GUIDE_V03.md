# Understanding the v0.3 study

## The engineering question

A router can save cloud tokens by answering easy requests locally and sending uncertain ones to a cloud model. Savings only matter when quality, reliability and latency meet the stated gates. The experiment can conclude that routing is unsuitable.

## From text to predictions

The training split fits the vocabulary and classifier. Development data selects a routing threshold. The official test split is reserved for the final check. Fitting vocabulary on test examples leaks information even when labels are hidden.

TF-IDF weights a word by its frequency in a document and its rarity across documents. A common form is tf(t,d) × log((1+N)/(1+df(t))) + tf(t,d). The vectorizer normalizes document vectors. Bigrams preserve phrases such as “card declined.” Logistic regression computes class scores from weighted features and converts them to probabilities with softmax. Training minimizes regularized log loss. The largest probability is a useful routing score, though it is not guaranteed to be calibrated.

Read `banking77.py` for deterministic splits and `run_quality_dev.py` for the fitted pipeline. The classifier sees text only. E0 provides a sanity check using the most common class.

## Quality and uncertainty

Accuracy is correct predictions divided by all examples. Class F1 is 2TP/(2TP+FP+FN). Macro-F1 averages class F1 equally. The confusion matrix shows which labels are confused. Invalid outputs and failures remain in the denominator. Coverage counts valid answers. A paired bootstrap resamples example indices with replacement, calculating the accuracy difference on each resample. The 2.5th and 97.5th percentiles form an approximate interval. It captures sample variation under an independence assumption and does not correct for dataset shift or contamination.

## Routing and cost

In `quality_routing.py`, the local prediction is accepted when valid and its confidence meets the threshold. Otherwise the cloud answer is used. Routing never reads the true label. Fallback latency adds local and cloud times. Cloud spend is input tokens × input rate plus output tokens × output rate, divided by one million. Cost per correct answer divides total estimated cloud cost by the number correct. Local hardware and energy are unmeasured. Zero cloud spend for a local request does not establish zero total cost.

Threshold selection uses development pairs and the predeclared gates. Freeze the selected threshold before testing. An infeasible policy produces no recommendation. Sample balance and uncertainty matter when interpreting results. The mock demo illustrates control flow only.

## Operational safety

`quality_experiment.py` accepts an injected adapter and stores sanitized measured metadata through the existing SQLite telemetry store. `experiment_ledger.py` reserves a request before calling the adapter. A completed item can be reused after restart; an uncertain item blocks automatic replay. The provider must also have retries disabled. The ledger is local and requires durable storage and an approved cap. No cloud runner is enabled by this milestone.

## Interview practice

1. Explain why train/dev/test separation matters and where leakage can occur.
2. Explain how macro-F1 differs from accuracy on imbalanced classes.
3. Trace a low-confidence request and calculate its total latency and cloud cost.
4. Explain why paired intervals are preferable when both models see the same examples.
5. Describe what happens when a process crashes after reserving a paid request.
6. Explain why a public benchmark may be contaminated and why local energy cost is unknown.

## Reproduce offline

From the repository root, run `uv sync --locked --extra research`, then `uv run --locked --extra research python -m scripts.fetch_banking77` and `uv run --locked --extra research python -m scripts.run_quality_dev`. The fetch downloads pinned public CSVs and verifies hashes. The scoring command reads only the training CSV and writes development metrics. Run `uv run --locked --extra research python -m scripts.quality_mock_demo` for the synthetic routing example. The generated report is a development artifact and must never be interpreted as held-out performance.

## Local model development run

The cached Qwen 0.5B model was evaluated on one development example per class. The first two runs failed at the endpoint and model lookup boundaries. A strict plain-text parser then rejected singleton JSON arrays. Protocol 1.1 accepts either exact form and rejects ambiguous outputs. The reports preserve these attempts. The current sample is too small to establish general model quality.

## Paired development evidence

The balanced comparison uses the same 77 examples for E1 and E2. E1 classified 67 correctly and E2 classified 15 correctly. The paired interval is exploratory and the sample contains only one example per class. Run `uv run --locked --extra research python -m scripts.compare_quality_local` to recompute it from stored predictions. A routing cost conclusion requires cloud outcomes and a frozen threshold.

## Reproducing the local model run

Use an already approved, cached snapshot of the pinned 0.5B revision. Start MLX on loopback with the snapshot directory as `--model` and set `HF_HUB_OFFLINE=1`. The server maps `default_model` to that directory. Run `uv run --locked python -m scripts.run_quality_local --snapshot "$SNAPSHOT"` from the repository root in a second terminal. Stop the server afterward. This writes the development report. The runner checks the snapshot directory revision, while the operator must verify the server was started from that snapshot. The local MLX runtime and weights require separate installation and approval.

## Interpreting timing

The MLX adapter measures time from request start to the first text chunk and to stream completion. Its output throughput includes prompt processing and transport. The reported mean is the mean of per-request rates. E1 P95 measures sequential single-example prediction calls after fitting. Different timing boundaries and sample sizes limit comparisons. Failed setup runs contain placeholder timeouts where explicitly noted.

## Calibration and paired evaluation

A classifier's maximum probability can differ from its observed correctness frequency. The study fits isotonic regression on development rows outside the paired sample. Reliability bins compare mean confidence with accuracy. ECE weights the absolute bin gaps by bin size. The correctness Brier score averages squared confidence errors. Risk at a threshold is the error fraction among accepted predictions. Coverage is the accepted fraction.

The balanced development sample gave raw ECE about 0.293 and isotonic ECE about 0.068. These are descriptive estimates on 77 examples, with noisy bins. The threshold is selected using development cloud outcomes and frozen before held-out scoring. Paired bootstrap draws use the same example indices across policies. Macro-F1 on a small sample is particularly unstable when classes are absent from resamples.

The live report replays routing with stored paired predictions. It adds local and cloud latency for fallback. It does not measure a deployed router. The existing optimizer supplies advisory comparisons and the study applies additional quality, failure and cost gates. No local energy or hardware costs are known.

## Reading the live result

A threshold of zero accepts every valid classical prediction. The routing replay therefore produces identical predictions to the classical baseline. A lower cloud bill alone cannot establish an adaptive-routing benefit. Compare against both baselines and inspect fallback frequency. The held-out results are descriptive for 77 balanced examples. Ordinary bootstrap resampling can omit classes, which depresses fixed-label macro-F1 intervals.

## Final interpretation

On the held-out sample, classical ML got 71/77 correct, Claude got 58/77 and Qwen got 21/77. The chosen threshold was zero, which accepts every valid classical answer. Routing therefore had no opportunity to improve on classical ML. Compare accuracy counts alongside macro-F1 and inspect invalid outputs. The paired bootstrap resamples the same examples for each policy. With one example per class, uncertainty is substantial and fixed-label macro-F1 intervals can be depressed when resamples omit classes.

The reported cloud cost is token usage multiplied by published rates. Replay estimates what a routing decision would have cost for the recorded outcomes. Actual deployment savings require measured operating costs and online traffic. The classical timer excludes fitting and calibration, while the LLM timers include streaming transport and response processing.

## Audit finding on uncertainty

With one example per class, ordinary bootstrap resamples omit many classes. The fixed-label macro-F1 calculation gives absent classes zero and the resulting percentile intervals are severely depressed. For example, classical held-out F1 was 0.9004 while its reported interval was 0.5052–0.6450. These intervals cannot be used as reliable 95% confidence intervals. A stratified bootstrap with one example per class cannot estimate within-class variation either. Keep the original outputs for audit and plan a larger independent evaluation before making inferential claims.

The [statistical amendment](V03_STATISTICAL_AMENDMENT.md) provides corrected paired accuracy reporting. Original macro-F1 bootstrap intervals are invalid and retained only for historical audit.
