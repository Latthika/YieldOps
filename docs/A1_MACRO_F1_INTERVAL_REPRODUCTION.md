# A1 legacy macro-F1 interval reproduction

Frozen baseline `0a6d8f6a2dc8591ff92f3780d30ddccb9c85fd77`. This fixture has
two synthetic classes with one correctly predicted example per class and two
identical policies. It uses seed 1 and 100 paired draws.

Run from the baseline and correction worktrees with Python 3.12 and the
repository dependencies available.

```sh
PYTHONPATH=src:. PYTHONDONTWRITEBYTECODE=1 python - <<'PY'
from collections import Counter
from pprint import pprint
from random import Random

from yieldops.evaluation.classification import classification_metrics
from yieldops.evaluation.quality_statistics import quality_intervals

truth = ["a", "b"]
labels = tuple(truth)
rng = Random(1)
draws = Counter(tuple(rng.randrange(2) for _ in truth) for _ in range(100))
print(sorted(draws.items()))
points = classification_metrics(truth, truth, labels=labels)
pprint({key: points[key] for key in ("accuracy", "macro_f1")})
pprint(
    quality_intervals(
        truth, {"first": truth, "second": truth}, labels, seed=1, replicates=100
    )
)
PY
```

| Observed output | Frozen baseline | A1 correction |
| --- | --- | --- |
| Full-sample accuracy and macro-F1 | 1.0 and 1.0 | 1.0 and 1.0 |
| Per-policy accuracy interval | `[1.0, 1.0]` | `[1.0, 1.0]` |
| Pairwise accuracy interval | `[0.0, 0.0]` | `[0.0, 0.0]` |
| Per-policy macro-F1 interval | `[0.5, 1.0]` | Field omitted |
| Pairwise macro-F1 interval | `[0.0, 0.0]` | Field omitted |
| Macro-F1 interval status | Field absent | `disabled` with reason |

The draws were `(0, 0)` 21 times, `(0, 1)` 29 times, `(1, 0)` 28 times
and `(1, 1)` 22 times. In the 43 draws that repeat one example, the other
class is absent from both truth and predictions. Its F1 denominator is zero.
The fixed-label average still divides by two, so the old zero-division rule
yields `(1 + 0) / 2 = 0.5` even though every prediction is correct. The
variation in this fixture comes entirely from which classes are present.

Within-class resampling would draw the same row every time for a class with
one observation. It can hold class counts fixed, but it cannot reveal how the
model would respond to another example from that class. A collapsed interval
from those draws provides no evidence about within-class variability. A1
leaves historical values in place and produces no new intervals for the study.

## Historical artifact inventory

| Artifact | Per-policy intervals | Pairwise intervals | Classification |
| --- | ---: | ---: | --- |
| [`dev_matched_evidence.json`](../experiments/quality_v03/results/dev_matched_evidence.json) | 2 | 1 | **Invalid.** The development comparison used the legacy fixed-label bootstrap on 77 examples with one per class. |
| [`live_review_v1.json`](../experiments/quality_v03/results/live_review_v1.json) | 8 | 12 | **Already withdrawn.** The v2 amendment invalidates all legacy macro-F1 intervals across development and held-out splits. |
| Private live-study `report.json` and its byte-identical archive copy | 8 per file | 12 per file | **Already withdrawn.** Both bootstrap sections exactly match v1. |
| [`live_review_v2.json`](../experiments/quality_v03/results/live_review_v2.json) | 0 | 0 | **Already withdrawn.** Each split records a null macro-F1 interval and explains the invalidation. |

The audit searched all 62 tracked result files, historical Git result
snapshots, and accessible local result copies, including the private live
report and its archive. Copies of the same artifacts share their
classification. The audit found no additional macro-F1 intervals with valid
supporting methodology and no unverified macro-F1 interval candidates in
those files. Numeric macro-F1 point estimates and accuracy intervals use
separate fields.

An in-memory replay of the frozen function joined the saved classical and
Qwen predictions by example ID and verified all 77 labels and their singleton
support. With the saved seed 20261115 and 2,000 draws, it exactly reproduced
the entire development `bootstrap` object. These are rounded displays of
the original invalid intervals.

| Development outcome | Stored interval, invalid | Full-sample macro-F1 point estimate |
| --- | ---: | ---: |
| Classical | [0.463636, 0.603896] | 0.829004 |
| Qwen | [0.055329, 0.130983] | 0.133117 |
| Classical minus Qwen | [0.369913, 0.513150] | 0.695887 |

The full-sample estimates are descriptive for the observed predictions.
The v2 amendment preserves the exact v1 point metrics on both live splits.
Coverage loss and zero division occur in the resampling calculation. They
provide no basis for discarding the full-sample scores.

The development artifact SHA-256 is
`090b0ae23812e5823a24992c7367e20eb404e45b73f4943f591c01e196d5ce3f`.
All 77 tracked paths under `experiments/` and `datasets/` matched the frozen
Git tree byte for byte in both worktrees. The development evidence script
refuses an existing output before loading the protocol and creates any new
result with exclusive mode so another writer cannot lose a file after the
early check.

## Scope and checks

- `quality_intervals` retains its argument signature and its existing accuracy
  calculations. Both report callers receive the same accuracy fields and an
  explicit macro-F1 status. The point-estimate code is unchanged.
- `live_review_v1.json` preserves the original invalid intervals and
  `live_review_v2.json` records their invalidation. Both reports stay frozen.
  The study fingerprint covers the changed source file, so the historical
  fingerprint remains associated with its original revision.
- The new regression failed against the baseline implementation and passed
  after the correction. The offline suite passed 295 tests and skipped three
  PostgreSQL tests that require a dedicated test DSN.
- In the follow-up, the overwrite regression failed before the guard and
  passed afterward. The targeted suite passed 40 tests. The full offline suite
  passed 296 tests and skipped the same three PostgreSQL tests. Ruff lint,
  formatting and Git whitespace checks passed.
