# Authorized v0.3 evaluation

The user authorized up to 154 Anthropic requests, zero retries and a cumulative $0.82 cap. This authorization covers the pinned Haiku model and the protocol below. The key must be exported securely in the terminal that runs the study. Never paste it into chat or store it in the repository.

## Allocation and integrity

The official training file yields 8,030 training and 1,969 development examples after deduplication. The official test has 3,080 rows, of which 8 are duplicate or overlap exclusions. The remaining 3,072 contain all 77 classes. The deterministic sample selects one row per class per split. Preflight checks hashes, overlap, class coverage and prompt size. It does not score held-out examples. Historical development runs used development data only. No held-out outcomes were used for model, prompt or threshold selection.

E1 and E2 are compared on the exact same 77 development and 77 held-out examples as E4. E3 is excluded because no additional model download is authorized. E5 replays E1 and E4 outcomes, so fallback requires no additional provider requests. Development uses 77 cloud requests and held-out uses 77. No retries or extra warmups are allowed.

## Calibration and gates

Fit an isotonic correctness calibrator on the other development rows, excluding the balanced development sample. Select the threshold on the paired development sample using the original accuracy, relative quality, failure and latency gates. Freeze the policy and development evidence hashes before held-out evaluation. Raw and calibrated top-label scores are assessed using reliability bins, expected calibration error and correctness Brier score. Risk-coverage tables show error among accepted predictions. These descriptive diagnostics do not establish calibration on future traffic. One example per class gives high uncertainty.

If no development threshold passes, use threshold 1.0 for diagnostic replay only and withhold recommendation. Held-out gates also require lower estimated cloud spend than always-cloud. The existing optimizer is advisory and its output is subject to the stricter study gates. No autonomous execution is permitted.

## Spending and interruption

The SQLite ledger under `.cache/quality-v03-live` reserves $0.00528 before each call. This derives from the 4,096-byte prompt bound, 1,024 framing allowance and 32 output tokens at $1/$5 per million input/output tokens. The 154 reservations total $0.81312. This is a conservative estimate based on text bounds, not a provider-enforced billing limit. Actual estimates use provider-reported usage. No cached response is reused outside the same frozen study and item. An interrupted or uncertain reservation blocks automatic repetition. Never delete or reset the ledger. Reconcile uncertain attempts with provider billing before any further action. Keep this directory private and backed up.

## Run locally

From the v0.3 repository, with the key securely exported and the existing pinned MLX snapshot and server installed, run

```sh
umask 077
PYTHONPATH=src:. uv run --locked --extra research python -m scripts.run_quality_study --approve-paid-study
```

The wrapper checks prerequisites, runs development, freezes the policy, runs local held-out inference, then runs cloud held-out inference and produces a private report. It stops its loopback server on exit. Use `--snapshot` and `--mlx-server` if the cached paths differ. If interrupted, rerun only with the same workspace and ledger. Completed requests are reused. An uncertain request requires manual review. Do not start a second runner concurrently.

Read the ledger without contacting the provider using `PYTHONPATH=src:. uv run --locked python -m scripts.quality_reconcile`. The private report includes all policies, paired bootstrap intervals, calibration, confusion matrices and disagreement IDs. Results are offline routing replay, not measured routed end-to-end latency. Local hardware and energy costs remain unmeasured. Review the report before sharing. No publication is authorized.

## Current execution status

Preflight passed. The execution environment did not inherit ANTHROPIC_API_KEY, so no paid requests were sent and no live results or spending ledger exist yet. The development-only calibration report is available in results/dev_calibration.json. Live evaluation remains pending secure local execution. The current study uses only the existing cached 0.5B model.

## Completed authorization

The study has completed all 154 authorized requests. The budget is exhausted by request count. Do not run additional paid requests. See V03_EVALUATION_REVIEW.md for results and reconciliation.
