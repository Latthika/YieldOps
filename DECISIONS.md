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
  scoring interface awaits the owner's specification.
