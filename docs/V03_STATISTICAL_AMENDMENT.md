# Post-evaluation statistical reporting amendment

The original protocol and predictions remain unchanged. This amendment changes reporting only. The original `live_review_v1.json` is preserved as historical output. Its macro-F1 intervals, including policy differences, are invalid for the intended uncertainty interpretation. Use `live_review_v2.json` for current reporting.

## Cause

The ordinary bootstrap draws 77 rows with replacement from 77 classes, one row per class. Many classes disappear in each draw. The scorer averages over the fixed 77 labels and assigns F1 zero when both support and predicted count are zero. That behavior is consistent with the point-score definition but depresses the bootstrap distribution. For example, held-out classical macro-F1 was 0.9004 and the legacy interval was 0.5052–0.6450. The same omission problem affects macro-F1 differences. Point estimates are unchanged.

A within-class bootstrap with one observation per class cannot estimate within-class variation. We report descriptive per-class outcomes and omit macro-F1 intervals. Collecting more independent examples would require a new approved study.

## Paired accuracy

The corrected report counts examples where each model alone was correct. It uses 2,000 paired example bootstrap draws for accuracy differences and an exact two-sided McNemar binomial test on discordant pairs. The test assumes independent pairs and exchangeable discordant directions under the null. The ordinary bootstrap treats examples as exchangeable and does not capture within-class variation in this fixed balanced design. Intervals and p-values are exploratory descriptions under these assumptions. They do not establish production-wide performance or equivalence.

On held-out examples, classical versus cloud has 14 classical-only and 1 cloud-only correct, with an accuracy difference of 13/77 and paired interval 7.79–25.97 percentage points. Exact McNemar p = 0.0009765625. Classical versus Qwen has 50 classical-only and 0 Qwen-only correct. Routing and classical agree on all examples. Each class has one held-out example.

## Reproduction

The reporting script reads existing saved predictions and the preserved historical report. It performs no inference. From the repository root use `PYTHONPATH=src:. uv run --locked --extra research python -m scripts.correct_quality_report` in a workspace with the original private study artifacts and pinned dataset. The script refuses to overwrite the amendment. The sanitized report is already included for inspection. No additional paid requests were made.
