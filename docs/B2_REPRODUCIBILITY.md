# B2 reproducibility

The frozen live revision is `490cfbfa6ce7c9f9fdec47a9f1214943eb7ffd54`.
Use an isolated checkout at that revision for any reconstruction of the
original report. Its protocol fingerprint is
`5219c5ebc8fb74e04203d75278030782262d7919e9c34913dd020e2efe426c0d`.
The rendered request-plan fingerprint is
`3ae7d8f29b62020885b84b777066e2946821f0ae482dc19001ace6ac4378e82d`.

The reproduction used Python 3.12.16, scikit-learn 1.9.1, NumPy 2.5.5,
SciPy 1.18.1, HTTPX 0.28.1 and Pydantic 2.14.3. Use the same versions,
dataset hashes, ordered training IDs and fixed seeds bound by the original
protocol. Claude predictions are read from the original ledger.

With authorized access to the original private campaign inputs, assign
`B2_PRIVATE` to the campaign directory, `BANKING77_CACHE` to the pinned CSV
cache and `NEW_REPORT` to a new private path outside the checkout. Run
from the frozen source checkout using the matching interpreter:

```sh
umask 077
PYTHONPATH=src:. python -B -m scripts.run_b2_evaluation \
  --protocol "$B2_PRIVATE/B2-PRE-DATA-PROTOCOL-V2.json" \
  --data-approval "$B2_PRIVATE/data-approval.json" \
  --statistics-spec docs/B2_STATISTICS.md \
  --cache "$BANKING77_CACHE" \
  --plan "$B2_PRIVATE/rendered/plan.json" \
  --spending-approval "$B2_PRIVATE/spending-approval.json" \
  --output "$NEW_REPORT" --report-only
```

The original private ledger must remain at the path named in the frozen
protocol. Report-only mode refits classical models and reads saved Claude
records. It does not access a provider or read a credential. The original
runner only serialized classical summaries. The separate offline
reproduction saved each fitted configuration's predictions by evaluation ID
and independently checked the saved statistics. Future B2 reports retain
classical predictions and truth IDs in the private output. That code change
updates the implementation fingerprint, so any new campaign requires a
new protocol and separate approvals. The original protocol and recorded
results are preserved.

The [aggregate file](b2-aggregates.json) supports figure regeneration
without access to private data. Use Matplotlib 3.10.6 and run
`python -m scripts.plot_b2_results` from the repository root.
