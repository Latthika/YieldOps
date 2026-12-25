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

Freeze requires explicitly reviewed, matched, completed live development
evidence and the hash of the user's statistical specification. The B2
orchestration must call `load_final_population` before `final_plan` and
`compare_campaign`. The first call requires authority to read final data.
The final plan has its own fingerprint and needs a separate spending and
execution approval before constructing a real provider. Reuse only the
reviewed classical conditions. A statistics callable is a seam for the
future user-authored method. No replacement bootstrap is implemented.

The report scores missing, invalid and failed predictions against the full
denominator. It withholds paired comparisons and the oracle when records are
incomplete or uncertain. The final-only oracle assumes perfect model
selection on matched examples. It estimates an accuracy upper bound under
that assumption and makes no claim about deployable routing or savings.
