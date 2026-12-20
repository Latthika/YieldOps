# Matched quality and latency study

Local Apple Metal MLX-LM, Qwen2.5-0.5B-Instruct-4bit, three trials per setting. The fixed 24-example classification set is synthetic. Generation used temperature 0, top-p 1 and 32 maximum tokens. Client P95 excludes client-side semaphore waiting.

| Concurrency | Successful requests | Median req/s | Median client P95 ms | Correct per trial |
|---:|---:|---:|---:|---|
| 1 | 72/72 | 16.196 | 203.65 | 5, 5, 5/24 |
| 2 | 72/72 | 17.403 | 261.28 | 5, 5, 5/24 |
| 4 | 72/72 | 24.578 | 285.60 | 5, 5, 5/24 |

All 216 requests succeeded. Accuracy was 5/24 in each trial. The model did not provide useful classification quality on this synthetic set. No production configuration or savings recommendation follows.

The study runs one model and one host. It does not measure GPU utilization, cost, representative quality or production capacity. Trial order was fixed and may introduce warmup or thermal effects. Raw prompts and outputs are excluded from reports.

Reproduce with an authorized local OpenAI-compatible model server and YieldOps configured to use it. Run `uv run python -m scripts.run_matched_quality_sweep --base-url http://127.0.0.1:8000 --model mlx-community/Qwen2.5-0.5B-Instruct-4bit --concurrency 1 --repetitions 3 --output NEW_REPORT.json`. Repeat with concurrency 2 and 4 and new output paths.

Source reports — `matched_quality_c1.json`, `matched_quality_c2.json`, `matched_quality_c4.json`.
