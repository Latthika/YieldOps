# Frozen v0.3 evaluation protocol

The machine-readable contract is [protocol.json](../experiments/quality_v03/protocol.json). Freeze it before inspecting held-out outcomes. Changes require a new protocol version and a fresh development decision. No held-out results have been produced.

## Question and comparisons

Test whether confidence-based routing reduces estimated cloud expenditure relative to always-cloud while meeting predeclared quality, reliability and latency constraints. A negative result is valid.

- E0 predicts the most frequent training label with deterministic tie-breaking.
- E1 fits TF-IDF word unigrams/bigrams and multinomial logistic regression on training only. Maximum predicted probability is the routing score. It has not been calibrated.
- E2 uses the existing MLX Qwen 0.5B checkpoint. E3 proposes the 7B 4-bit MLX checkpoint, subject to download approval.
- E4 uses native Claude Haiku 4.5. E5 starts with E1 and falls back to E4 on invalid output, failure or confidence below a development-selected threshold.
- Always-local and always-cloud are the comparison policies. E5 uses paired recorded outcomes for analysis. It does not send another request for a fallback during offline replay.

## Data separation

Verify hashes, deduplicate official training rows, then sort within each label by SHA-256 of seed and normalized text. Allocate the first floor(20%) per class to development. Fit vocabulary and classifier only on training. The official test remains sealed until the threshold and live plan are approved. Remove normalized training overlap at final evaluation. Do not tune after seeing test results.

## Metrics and gates

Accuracy counts failed and invalid outputs as incorrect. Macro-F1 averages class F1 equally. Confusion matrices include an invalid column. Report per-class F1, coverage, request failure rate, fallback fraction, P95 latency, tokens, TTFT when available and estimated cloud cost per correct answer. Local hardware and energy costs remain unmeasured. Batch timing is not request latency. Paired bootstrap resamples example pairs 2,000 times with a fixed seed for percentile 95% accuracy-difference intervals. Small samples give unstable intervals.

On development pairs evaluate thresholds in the contract. Require accuracy at least 0.80 and no more than 0.02 below cloud, failure rate at most 0.01 and P95 at most 3 seconds. Minimize estimated cloud cost among feasible policies, breaking ties by fallback rate. Freeze the threshold before held-out evaluation. If no policy qualifies, withhold a recommendation. Include local and cloud time on fallback. Gate outcomes on held-out data again without changing the threshold. The existing approval boundary remains in force.

## Execution status

E0/E1 development results are measured. E2 has a measured 77-example balanced development run. E3–E5 cloud-dependent comparisons are pending. The routing mock demo uses invented outcomes and cannot establish savings. The balanced live sample is a preliminary comparison, not a precise estimate of production quality. Full development and test populations differ from the balanced live sample; report sample-specific gates and intervals explicitly.

## Development parser revision

Protocol 1.1 accepts an exact label or a singleton JSON string array containing an exact label. This was added after local development responses exposed a format mismatch. The original strict-format result and failed endpoint/model lookup reports are retained. No held-out examples were scored. This parser change is frozen before held-out evaluation.

## Measured development results

E0 reached 1.88% accuracy on 1,969 development examples. E1 reached 88.12% accuracy and 0.880 macro-F1. On the same balanced 77 examples, E1 reached 87.01% and E2 reached 19.48% accuracy. E2 macro-F1 was 0.133. The paired E1 minus E2 accuracy interval was approximately 55.8–77.9 percentage points. These exploratory development results do not establish held-out performance. E2 used the cached MLX snapshot with streaming and a 32-token limit. See the JSON reports for timing, usage, failures and confusion counts.

The measured E2 run reported 17 invalid outputs and no transport failures. It recorded provider-local usage for 77 requests. The E1 full-development P95 was approximately 0.19 ms and E2 balanced-sample P95 approximately 112 ms in one run. Timing boundaries differ and these are not production benchmarks. E1 and E2 paired evidence is stored without raw request text.

The post-evaluation [statistical amendment](V03_STATISTICAL_AMENDMENT.md) invalidates macro-F1 bootstrap intervals. The frozen protocol, predictions, thresholds and gates remain unchanged.
