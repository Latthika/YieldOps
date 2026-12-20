# Real Local Model Baseline (EXP-M2-REAL)

**Status:** Executed and provenance-checked. Full result: `milestone_2_mlx_local_benchmark.json`.

- Host: Apple M4, 16 GB unified memory, macOS 15.6.1.
- Runtime: MLX 0.33.0, MLX-LM 0.32.2.
- Model: `mlx-community/Qwen2.5-0.5B-Instruct-4bit`, Apache-2.0 model card, revision `a5339a4131f135d0fdc6a5c8b5bbed2753bbe0f3`.
- Workload: one warmup excluded, then 30 classification requests at concurrency 1; seed 42; max output 32; temperature 0.2; top-p 1.0.
- Outcome: 30/30 HTTP successes; no transport errors; 30/30 measured timings and 30/30 measured server usage counts.

| Metric | P50 | P95 | P99 |
|---|---:|---:|---:|
| Client HTTP latency (ms) | 233.87 | 372.29 | 414.39 |
| TTFT (ms) | 47.52 | 60.89 | 62.60 |
| TPOT (ms/token) | 8.35 | 12.31 | 12.46 |
| Backend end-to-end (ms) | 231.68 | 369.94 | 411.79 |
| Output tokens/second | 94.55 | 134.99 | 145.61 |
| Input token count | 45 | 45 | 45 |
| Output token count | 25 | 30 | 30 |

The workload is synthetic and tests no classification accuracy, safety, robustness, or business usefulness. Timing includes client/server transport and scheduling effects; it is not GPU kernel time. This single warm local experiment does not establish production capacity or CUDA performance. See also the separate repeated concurrency comparison in `milestone_4_concurrency.md`.
