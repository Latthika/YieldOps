# Engineering decisions

- Compare B1 classical conditions on the full development partition and on
  the same predefined balanced query sets offered for the Claude campaign.
- Keep TF-IDF and classifier fitting inside each training subset. Use five
  fixed nested subset seeds and a single full-data fit.
- Match the first classical subset and the few-shot prompt demonstration set.
  Use lexical similarity for review and leave semantic judgments to readers.
- Keep scientific settings, prompt hashes, approvals and billing assumptions
  bound to fingerprints. Keep row-level evidence outside the worktree.
- Reserve the final test data for later approved execution. The statistical
  scoring specification was later recorded in [B2 statistics](docs/B2_STATISTICS.md)
  and used for B2.
- Defer full few-shot held-out evaluation based on B1 development evidence.
  It improved paired accuracy by three answers on 153 examples and cost 2.32
  times as much per completion. Its held-out effect is unknown.
- Compare full-training logistic regression with zero-shot Claude as the
  primary B2 result. Retain all five seeds at each reduced training size as
  secondary evidence. Restrict the descriptive upper bound to the two primary
  models.
- Separate approval of the pre-data protocol and statistical specification
  from spending approval tied to the rendered request fingerprint.
- Preserve the original B2 protocol and use revision 2 for the expanded
  learning curve, the fixed paired statistical method, and explicit resume
  approval tied to the original ledger identity and attempt state.
- Keep min_df=2 primary and report min_df=1 as sensitivity. A reduced cap
  meets the descriptive benchmark only if every predetermined seed meets
  both Claude metrics on the same examples.
- Keep the live B2 report and ledger immutable. Reproduce in a separate
  private location using the frozen revision and retain per-example classical
  outcomes in future private reports. Publish only aggregate evidence.

## AWS staging placement and teardown evidence

The staging subnet defaults to `us-east-1d` and exposes a configurable Availability Zone. Operators check the instance offering in their own account before planning. Launch volumes carry the deployment ownership tag. The live acceptance report records manual cleanup as the observed result because the corrected private automatic path has not been retested live. [AWS validation](docs/AWS_STAGING_VALIDATION.md)

## Single-GPU vLLM campaign

Use one pinned model and compare only the scheduler cap under fixed synthetic load. The protocol separates client delivery times from vLLM engine histograms, excludes warm-up, and restricts p95 reporting by sample size. Check GPU initialization and telemetry agreement before measuring. Freeze the fixed detection comparator at twice the measured short-prompt concurrency-1 median before detection. Keep model files and raw run data outside Git. [Campaign protocol](docs/VLLM_T4_CAMPAIGN.md)


The as-run setup used `pip install --no-deps --require-hashes` with the full dated lock and selected Triton attention. These compatibility corrections preceded benchmark collection. The experiment kept its comparison and detection rules. [As-run evidence](docs/VLLM_T4_RESULTS.md)
