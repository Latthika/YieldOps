# BANKING77 development and final evaluation

B1 uses the existing BANKING77 train/development split and the pinned research
dependencies. The historical protocol and saved results remain intact. Run from
the repository root and use fresh output directories outside the worktree.
Both commands write private data.

```sh
uv run --locked --extra research python -m scripts.run_b1_offline \
  --cache /path/to/banking77-cache --output /private/path/b1-offline
uv run --locked --extra research python -m scripts.prepare_b1_campaign \
  --cache /path/to/banking77-cache --historical-outcomes /private/path/heldout.json \
  --output /private/path/b1-campaign
```

The first command fits train-only character TF-IDF for lexical diagnostics.
It then fits the historical classifier separately for each nested training
subset. It reports development performance and keeps the row-level join keys
and review examples private. The second command opens only the training CSV
and the saved historical outcome JSON for its exclusion IDs. It renders
development prompts and writes draft manifests. Neither command can open the
official test CSV or invoke a provider.

## Later approval and final evaluation

The development manifest pins the classifier fits, paired query IDs, prompt
hashes, demonstration IDs, provider configuration, measured software versions,
implementation fingerprint, and planning rates. A live caller must obtain
approval for the fingerprint, population, model, price assumptions, dollar cap,
request count, and private ledger path before supplying a provider factory.
Pass the resolved private ledger path as the approval's `ledger` field. Use
the same ledger on resume. Its persisted reservations account in integer
microdollars and block retries of uncertain requests. Before any live run,
confirm the price schedule and workspace billing controls with the operator.
Local token reservations are planning estimates.

## Zero-shot final scope

B1 closed with 307 Claude completions and one preserved zero-shot
authentication rejection. Few-shot answered 124 versus 121 of the 153 paired examples correctly.
This development difference is inconclusive. Its estimated cost per completion
was 2.32 times that of zero-shot. The owner deferred full few-shot evaluation
using development evidence. Its held-out effect is unknown.

The published B2 evaluation used full-training logistic regression and Claude Haiku 4.5 zero-shot
as the primary comparison. See the [held-out results](BENCHMARKS.md#b2-held-out-intent-evaluation). All five predetermined seeds at each reduced
training size are secondary evaluations. Report results for every seed without
selecting a winner on final data.

The zero-shot protocol in `b2_protocol` pins the prompt, schema, model settings,
ordered training IDs, exclusion procedure and local reservation ceiling.
`scripts.prepare_b2_zero_shot` requires explicit local data-access authorization
and the fingerprint of an approved statistical specification before it reads the
test CSV. It materializes the exact request plan privately. Any subsequent
provider execution requires a separately approved exact request fingerprint,
scorer hash and reservation. Existing B1 manifests and tools remain historical
evidence of that campaign.

Report missing, invalid and failed predictions against the full planned
denominator and distinguish their counts. The descriptive accuracy upper
bound counts examples answered correctly by either primary model and requires
complete paired outcomes. It describes the maximum observed accuracy available from the two models.

The [B2 statistical specification](B2_STATISTICS.md) defines the paired,
class-stratified bootstrap, operational failure handling and decision margin.
Revision 2 retains all seeds at caps 1, 5, 10, 20, 40 and 70 and reports both
min_df settings. Only min_df=2 is primary. Run the train-only study with
`python -m scripts.run_b2_development --help`. The frozen pre-data protocol
binds the statistical specification and implementation hashes.

On interruption, only an explicitly authorized resume may use the original
ledger. Each reservation counts against the original limits before a provider
call. Every attempted item stays excluded from replay, including requests
with an uncertain result. The final report reads the accumulated ledger and
shows incomplete operational evidence when outcomes remain unresolved.
