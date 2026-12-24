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
