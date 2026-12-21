# Proposed live evaluation — approval required

No paid requests or model downloads were made during the offline foundation.

## Proposed scope

Select one deterministic example per class from development and one per class from the overlap-filtered official test, using the protocol seed. This yields 77 + 77 = 154 cloud requests to `claude-haiku-4-5-20251001`. Use zero retries, a 32-token output cap, a 4,096-byte UTF-8 prompt limit and a 30-second timeout. Verify class availability and overlap before reserving any request. Abort if the sample cannot be formed. Reuse paired cloud outputs for routing replay. Do not call the provider again for E5.

The existing native adapter reserves a conservative input bound of prompt bytes plus 1,024 framing tokens. At $1/million input and $5/million output tokens, the maximum per request is $(4096 + 1024 + 32 × 5)/1,000,000 = $0.00528. For 154 requests this is $0.81312. Proposed cumulative cap is $0.82, subject to approval. This is a conservative planning bound, not a provider invoice. Recheck current [pricing](https://platform.claude.com/docs/en/models/haiku-4-5/overview) before execution. Actual usage and cost must be recorded per request. Never reset the durable ledger after interruption.

E2 is `mlx-community/Qwen2.5-0.5B-Instruct-4bit` at revision `a5339a4131f135d0fdc6a5c8b5bbed2753bbe0f3`. E3 is proposed `mlx-community/Qwen2.5-7B-Instruct-4bit` at revision `c26a38f6a37d0a51b4e9a1eb3026530fa35d9fed`. Each would receive 154 local requests with the same prompt and output limit. The 7B repository totals approximately 4.30 GB and has Apache 2.0 licensing. The 0.5B repository totals approximately 290 MB and has Apache 2.0 licensing. Sizes are repository metadata, not peak RAM. The host has 16 GiB unified memory; 7B 4-bit is plausible but peak memory and runtime compatibility remain unverified. No download is approved. Check the [7B card](https://huggingface.co/mlx-community/Qwen2.5-7B-Instruct-4bit) and [0.5B card](https://huggingface.co/mlx-community/Qwen2.5-0.5B-Instruct-4bit).

At an assumed 1–5 seconds per cloud request, sequential cloud time is approximately 2.6–12.8 minutes. The timeout ceiling is 77 minutes excluding setup. Local runtime is unmeasured and depends on load, generation speed and model startup. Run sequentially initially. Record warmup separately, with any additional calls explicitly approved. No energy estimate is available.

## Approval and sequencing

First approve the dataset sample, models, download size, request limit and cap. Run development pairs first, select and record the threshold, then freeze it before scoring held-out examples. Evaluate only the fixed threshold on held-out pairs. Stop on authentication, budget, provenance or uncertain request status. The current injected adapter and ledger are tested foundations; a live orchestration command and authorization record still require review before use. A failed gate blocks a recommendation.

## Local development evidence

E2 ran on the cached 0.5B snapshot on 77 balanced development examples. The first endpoint and offline model lookup attempts failed. The strict plain-text parser produced zero accuracy because outputs used singleton JSON arrays. Protocol 1.1 accepts exact labels in either representation. See the preserved reports in experiments/quality_v03/results. E3 has not run. E1 is the proposed local side of E5.

The initial local sample is exploratory. The 154-request cloud proposal remains unapproved. The local runner requires a pinned snapshot and a loopback server. The MLX default_model alias must be used with the server started from that snapshot.

The cloud plan uses a balanced development sample to choose the threshold and a separate balanced held-out sample for the final check. This design provides only one observation per class in each partition, so uncertainty will be large. The proposed 154 requests are the total cloud count, including any fallback evaluation. Any additional local E3 run and its download require approval. The conservative cap is based on the byte bound and framing allowance, not an exact tokenizer guarantee. Enforce the provider adapter's zero-retry setting and stop before sending if the reservation cannot be made.
