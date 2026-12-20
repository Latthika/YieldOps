# Local general-purpose task sweep

Apple Metal MLX-LM served the cached Qwen2.5-0.5B-Instruct 4-bit checkpoint at revision `a5339a4131f135d0fdc6a5c8b5bbed2753bbe0f3`. The fixed synthetic dataset contains two extraction, two summarization and two question-answering examples. Three trials at each concurrency used temperature 0, top-p 1 and 128 maximum output tokens.

| Concurrency | Requests succeeded | Correct tasks per trial | Median requests/s | Median client P95 |
|---:|---:|---|---:|---:|
| 1 | 18/18 | 0, 0, 0 of 6 | 6.46 | 204.59 ms |
| 2 | 18/18 | 0, 0, 0 of 6 | 9.42 | 239.98 ms |
| 4 | 18/18 | 0, 0, 0 of 6 | 10.52 | 407.05 ms |

Extraction requires exact fields, question answering requires normalized exact match, and summarization requires LCS F1 at least 0.7. The summary threshold is exploratory. No task qualified, so cost per correct task is undefined. No hourly rate was supplied. This tiny synthetic set and fixed trial order cannot establish production quality or capacity.

The JSON report contains per-trial metrics, the dataset hash, generation settings and supplied revision. It excludes raw prompts and outputs. Timing excludes client semaphore waiting, and throughput includes all attempts.

With an authorized local API serving the model, run the command below using a new output path.

```sh
uv run python -m scripts.run_task_quality_sweep --base-url http://127.0.0.1:8000 --model mlx-community/Qwen2.5-0.5B-Instruct-4bit --model-revision a5339a4131f135d0fdc6a5c8b5bbed2753bbe0f3 --summary-lcs-min 0.7 --concurrency 1 2 4 --repetitions 3 --output new_task_sweep.json
```

An optional `--hourly-usd` estimates the trial's wall-time allocation from a supplied rate. It excludes idle time outside the trial and is not billing evidence.


## Prompt format investigation

A direct and an instruction-prefixed prompt format each ran three trials of six examples at concurrency 1. Both completed 18/18 requests and scored 0/18 under strict correctness rules. A direct comparison of streaming and non-streaming responses for one synthetic extraction prompt returned identical text. The response used a Markdown JSON fence, which strict JSON rejects. A separate fence-tolerant score is now recorded alongside the strict score. Both formats still scored zero exact fields after fence removal. These results do not establish general model quality.

Reports are in `mlx_task_format_scored_direct.json` and `mlx_task_format_scored_task_instructions.json`. The `--prompt-format task_instructions` option adds fixed task instructions without exposing reference answers. The strict metric remains the correctness gate.

## Baseline versus candidate decision

`scripts.compare_task_sweeps` compares reports with matching model revision, dataset hash, generation settings, prompt format and correctness rules. It checks each task category separately and requires a supplied hourly rate to estimate cost per correct task. A missing rate or zero correct tasks prevents a cost recommendation.

The fresh local instruction-format sweep compared concurrency 1 with 4 over three trials each. Median P95 was 118.53 ms and 391.03 ms respectively. Both had zero qualifying tasks. The illustrative 0.8 accuracy, 600 ms P95, 0.02 error and 10% cost-reduction limits yielded no recommendation. No hourly rate was supplied. See `mlx_task_decision_sweep.json` and `mlx_task_decision.json`. The limits are exploratory, not approved service objectives.

The provenance-aware rerun measured median P95 of 168.04 ms at concurrency 1 and 410.62 ms at concurrency 4. Both again scored zero in each category. These are the values in the current decision reports.
