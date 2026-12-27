# Project status

YieldOps v0.4.1 remains published. The B2 evaluation and offline reproduction
are complete on the local `codex/yieldops-b1` branch.

- B1 development and B2 live evaluation are closed. B2 recorded 2,995 valid
  zero-shot Claude outcomes, zero retries and $4.704080 in estimated API use.
- Reproduced all 62 frozen classical fits and saved 185,690 predictions
  privately. All 604 checked deterministic fields matched the original
  report. The report now retains per-example classical records for future
  campaigns.
- Full-training logistic regression met the frozen BETTER rule on BANKING77.
  See the [benchmark and limitations](docs/BENCHMARKS.md#b2-held-out-intent-evaluation).
- The publication candidate includes aggregate results and figures.
  Publication awaits explicit approval. Full-stack AWS deployment remains
  unverified.
- Local regression passed 322 tests. Three PostgreSQL tests were skipped
  because a dedicated test database was unavailable. Ruff, formatting,
  lockfile, local documentation links and publication checks passed.
