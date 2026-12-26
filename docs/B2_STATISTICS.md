# B2 statistical specification

The primary comparison is full-training logistic regression with word TF-IDF
`min_df=2` minus zero-shot Claude Haiku 4.5
(`claude-haiku-4-5-20251001`). Both use the same 2,995 previously unscored
eligible BANKING77 official-test examples. Positive accuracy differences favor
logistic regression. Report differences in percentage points.

## Resampling and decisions

Use 10,000 bootstrap replicates with NumPy's PCG64 and seed 20261231.
Sample questions with replacement within each true intent, preserving each
observed class count. Use identical indices for every model in a replicate.
Compute paired accuracy and fixed-label macro-F1 differences within each
replicate, and use linear 2.5th and 97.5th percentiles. Require support for
all 77 frozen intents. A singleton is retained in every draw. Its within-class
variation cannot be estimated. Expected macro-F1 uses all fixed labels with
zero contribution when the F1 denominator is zero.

Apply strict bounds to the unrounded primary accuracy interval, in order.
Report BETTER if the lower bound exceeds zero, GOOD ENOUGH if it exceeds
−0.02, NOT GOOD ENOUGH if the upper bound is below −0.02, and NO CLEAR ANSWER
otherwise. A lower bound of zero permits GOOD ENOUGH. A lower bound of −0.02
does not meet that decision. An upper bound of exactly −0.02 does not meet
NOT GOOD ENOUGH. The two-percentage-point margin is the owner's practical
criterion for this study.

## Operational outcomes and supporting analyses

Keep the full planned denominator. The mutually exclusive categories are
valid, invalid, failed, uncertain, and missing. Invalid and unavailable
predictions get zero accuracy credit and count as false negatives in
macro-F1 without creating an intent label. Report both models' accuracy and
macro-F1, the paired macro-F1 interval, and the four paired correctness cells.
The exact two-sided McNemar test uses only discordant pairs and tests whether
either discordance direction is equally likely under the equality null.
It assumes independent question pairs, with dependence allowed within a pair.
This is supporting evidence and answers a different question from
non-inferiority.

When outcomes are missing or uncertain, report hypothetical accuracy
sensitivity scenarios with both models' unresolved outcomes correct,
classical worst case, and classical best case. Invalid and known failed
predictions stay incorrect. Report a separate complete-pair analysis with
its denominator, distinct from the primary full-population analysis. Treat
failed, missing or uncertain execution as incomplete operational evidence.
The perfect-router accuracy bound counts examples where either primary model
is correct. Report both improvements over the individual models. With
unresolved outcomes, report the observed conditional bound and the upper
sensitivity bound if all unresolved outcomes were correct.

Show every predetermined seed for each training cap and both min_df
settings, plus the arithmetic mean, minimum and maximum of accuracy and
macro-F1, and actual labeled sample counts. Report the smallest tested
condition meeting Claude on both metrics, require that every predetermined seed at that cap meets both metrics, and keep final outcomes out of model selection.

## Synthetic coverage check

Use seed 20270101 to generate 400 independent datasets with three fabricated
classes of sizes 25, 50 and 75. Within every class, the probabilities of both
correct, classical only correct, Claude only correct, and neither correct are
0.58, 0.14, 0.09 and 0.19. Correctness is positively correlated and the true
paired difference is 0.05. Apply the 10,000-replicate production bootstrap
with seed 20261231 to each dataset. Prespecify acceptable empirical coverage
as 0.92–0.98 inclusive, and report the Monte Carlo standard error. This checks
one specified distribution and does not guarantee coverage in other settings.

## Limitations

The evaluation covers one dataset and task family, one Claude version and
prompt, and fixed fitted classical models. Uncertainty is conditional on
observed class counts. The procedure does not estimate variability from
retraining, alternative splits, prompt selection or provider changes.
Lexical similarity may influence results and measures text overlap rather
than semantic duplication. Conclusions apply to this workload. The
perfect-router bound provides no evidence of deployable routing.
