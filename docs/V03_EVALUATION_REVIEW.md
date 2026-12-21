# v0.3 evaluation review

**Reporting corrected in the post-evaluation amendment.** The original bootstrap intervals are retained as historical output and cannot be interpreted as reliable 95% confidence intervals for this design.

## Outcome

The authorized study completed 154 Anthropic requests, 77 development and 77 held-out, with no retries or uncertain ledger entries. Estimated expenditure was **$0.107754**, below the $0.82 cap. The ledger reserved $0.81312 as a conservative upper estimate. Provider billing has not been independently checked. No further calls are authorized by this completed allocation.

The development-selected threshold was **0.0**. It accepted every classical prediction, resulting in zero fallback on both splits. Adaptive replay therefore equals always-classical. The held-out gates passed on this sample, but the experiment provides no evidence that switching to Claude improves the classical baseline. The existing optimizer selected always-legacy-cheap (reported as `always_cheap`) and the study permits the adaptive policy under its gates. This is a degenerate policy, not evidence for a useful adaptive controller.

## Matched results

| Split | Policy | Correct | Accuracy | Macro-F1 | P95 ms | Estimated cloud USD |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Development | Logistic regression | 67/77 | 87.01% | 0.829 | 0.190 | 0 |
| Development | Qwen 0.5B | 15/77 | 19.48% | 0.133 | 112.31 | 0 |
| Development | Claude Haiku 4.5 | 48/77 | 62.34% | 0.567 | 504.43 | 0.053914 |
| Development | Routing replay | 67/77 | 87.01% | 0.829 | 0.190 | 0 |
| Held-out | Logistic regression | 71/77 | 92.21% | 0.900 | 0.184 | 0 |
| Held-out | Qwen 0.5B | 21/77 | 27.27% | 0.208 | 81.31 | 0 |
| Held-out | Claude Haiku 4.5 | 58/77 | 75.32% | 0.703 | 480.92 | 0.053840 |
| Held-out | Routing replay | 71/77 | 92.21% | 0.900 | 0.184 | 0 |

Each partition contains one example per class. E1, E2 and E4 use identical IDs. E3 was not run. Replay uses stored paired outcomes, with local plus cloud latency when fallback occurs. It is not a measured end-to-end deployed router. Zero cloud spend for local policies excludes unmeasured hardware and energy costs.

## Uncertainty

On held-out data, paired bootstrap E1 minus Claude accuracy is +16.88 percentage points, with a 95% interval of +7.79 to +25.97 points. Adaptive minus classical is exactly zero by construction. Individual accuracy intervals are 85.71–97.40% for E1, 18.18–37.66% for Qwen and 66.23–84.42% for Claude. The 2,000 ordinary paired example resamples are exploratory. One example per class cannot estimate within-class variation reliably. Resampling omits some classes, making fixed-label macro-F1 bootstrap intervals especially difficult to interpret. No production equivalence or generalization claim is supported.

## Calibration and failures

Raw versus isotonic ECE was 0.293 versus 0.068 on development and 0.270 versus 0.042 on held-out. Held-out correctness Brier scores were 0.151 and 0.059. Calibration was fitted on other development rows. At held-out threshold 0.9, coverage was 49/77 and observed risk was zero. This is a small descriptive subset and was not the selected policy.

All provider requests completed. Qwen had 17 invalid development outputs and 20 invalid held-out outputs. Claude had zero and one respectively. Invalid outputs count as incorrect. One held-out example had true label `balance_not_updated_after_bank_transfer`, classical predicted that label, and Claude predicted `pending_transfer`. Qwen returned no valid label for that example. Other disagreements and full confusion matrices are in the aggregate report.

## Spending

Provider-reported usage totaled 101,154 input and 1,320 output tokens. At $1 and $5 per million respectively, the estimate is $0.107754. Claude mean TTFT was 391.60 ms development and 377.43 ms held-out. No invoice was checked. The persistent ledger has 154 complete entries and zero uncertain entries.

## Evidence and reproduction

The historical [aggregate report](../experiments/quality_v03/results/live_review_v1.json) and corrected [report](../experiments/quality_v03/results/live_review_v2.json) preserve point metrics, confusion matrices, calibration and cost evidence. The historical report contains invalid macro-F1 intervals. The corrected report contains paired accuracy intervals and exact McNemar tests. Raw responses, database, logs and the full private report remain in `.cache/quality-v03-live` and are excluded from Git.

Run `PYTHONPATH=src:. uv run --locked --extra research python -m scripts.quality_reconcile` to inspect the ledger without contacting the provider. `python -m scripts.export_quality_review` regenerates the aggregate export from the saved private artifacts. Do not repeat the paid study or reset the ledger. The frozen protocol fingerprint matched the manifest and policy. See [live run instructions](V03_LIVE_RUN.md) for the original procedure.

## Recruiter-facing evidence

- Evaluated three classifiers on matched, version-pinned BANKING77 samples with separate development and held-out partitions.
- Built durable request reservations, zero-retry execution, paired bootstrap comparisons and confidence calibration diagnostics.
- Found that the selected zero-threshold policy reduced estimated cloud spend by avoiding all cloud calls, matching the classical baseline. The study does not establish an advantage for adaptive routing.

No release, publication or cloud deployment has been performed.

## Final audit and measurement boundaries

The manifest, policy and current executable fingerprint matched. The policy's development evidence hash matched the saved development results. The policy file predates the first held-out cloud timestamp. The ledger contains 77 matching IDs in each split, all 77 classes, and no normalized overlap between samples. The pinned train and test hashes were verified; eight test rows were excluded for duplicates or overlap. The held-out rows were inspected by code for overlap, coverage and prompt bounds, and scored after policy freeze. No held-out outcomes were used to select the threshold.

Accuracy uses all 77 examples in each split. Macro-F1 averages per-class 2TP/(2TP+FP+FN) over all 77 labels. Independent recomputation from each confusion matrix matched the stored scores. Invalid outputs count as incorrect. Transport failures count as incorrect and are reported separately. The cloud and Qwen runs had zero transport failures; invalid outputs remain in the denominators.

Classical latency times a single local `predict_proba` call after fitting, including TF-IDF transformation and classifier prediction. It excludes training and the subsequent isotonic prediction. Qwen latency starts in the HTTP adapter before the streaming request and ends after consuming the stream. Claude latency starts in the native adapter before request preparation and ends when the response is assembled. Both include client-side transport and provider processing. TTFT measures time to the first nonempty text chunk. The different boundaries and single sequential runs limit direct latency comparisons.

The routing replay adds local and cloud time on fallback. The selected threshold generated no fallback, so replay cost was zero cloud expenditure and its predictions equaled classical. The $0.053840 held-out always-cloud figure is estimated from observed provider token counts and published rates. The difference is an estimated counterfactual cloud charge, with local operating costs unmeasured. There was no measured online router or verified financial saving.

## Release-blocking statistical audit

The ordinary bootstrap samples 77 examples with replacement from a set containing one example per class. It typically omits many classes. The scorer assigns zero F1 to absent classes and averages over the fixed 77-label set. This causes substantial downward bias in bootstrap macro-F1. For example, held-out classical macro-F1 is 0.9004 while the reported percentile interval is 0.5052–0.6450. The cloud point estimate 0.7035 also lies above its reported interval of 0.3853–0.5281.

These intervals do not support the intended uncertainty interpretation. A within-class bootstrap is also uninformative with one observation per class. Accuracy intervals and paired differences assume exchangeable examples and do not capture within-class variation under this stratified design. Keep them descriptive and avoid claims of significance or equivalence. The observed counts and point metrics remain valid for the selected examples.

The post-evaluation amendment corrects reporting without changing the experiment. Preserve the protocol, threshold, raw reports and historic intervals. A future approved statistical plan should specify the target population and obtain multiple independent examples per class or report point estimates with explicit uncertainty limitations. No new paid calls or held-out tuning were performed.

See [the statistical amendment](V03_STATISTICAL_AMENDMENT.md) for corrected paired accuracy comparisons and limitations. Historical macro-F1 intervals are invalid.
