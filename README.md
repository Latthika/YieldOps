# YieldOps

[Project website](https://latthika.github.io/YieldOps/)

YieldOps is a prototype for deciding whether an inference configuration is worth using. A faster or cheaper model can still miss a task's quality requirements. YieldOps records latency, token use and failures, compares saved outcomes against explicit constraints, and puts recommendations through human review.

```mermaid
flowchart LR
  C[Client] --> A[FastAPI] --> B[Inference backend]
  B --> T[Telemetry and storage]
  T --> P[Prometheus]
  T --> E[Quality and cost checks]
  E --> H[Human review]
```

The default backend simulates inference. Optional adapters connect to OpenAI-compatible servers and Anthropic. The API can store telemetry in SQLite or PostgreSQL. The review workflow can withhold a recommendation and records approval decisions. [Architecture](docs/ARCHITECTURE.md)

## What the experiments showed

**B2 held-out result.** On 2,995 previously unscored BANKING77 examples,
full-training logistic regression achieved **87.95% accuracy** and **0.8799 macro-F1**.
Zero-shot Claude Haiku 4.5 achieved **77.23% accuracy** and **0.7627 macro-F1**.
The paired accuracy difference was **+10.72 percentage points**
(95% interval **+9.18 to +12.22**), meeting the prespecified **BETTER** rule
for this task. The test compared a classifier fitted on 8,030 labeled
examples with a zero-shot prompt. It included no held-out few-shot condition.
[Published B2 results, methods and learning curves](docs/BENCHMARKS.md#b2-held-out-intent-evaluation)

**Single-T4 vLLM campaign.** YieldOps checked native telemetry against a real
vLLM 0.11.2 server and measured 36 load windows across 12 conditions. The default
scheduler won three of four matched comparisons. Neither setting met the
five-second p95 limit for long prompts at concurrency 16. Controlled detection
trials used injected faults and synthetic prompts.
[GPU and detection results](docs/VLLM_T4_RESULTS.md)

### Earlier 77-example study

**Development data.** Logistic regression correctly classified **1,735 of 1,969 examples (88.1%)** on the full development partition. The held-out comparison below uses a separate 77-example sample. [Saved development result](experiments/quality_v03/results/dev_classical.json)

| BANKING77 held-out policy | Correct | Accuracy | Macro-F1 |
| --- | ---: | ---: | ---: |
| Logistic regression | 71/77 | 92.21% | 0.900 |
| Claude Haiku 4.5 | 58/77 | 75.32% | 0.703 |
| Local Qwen 2.5 0.5B, 4-bit | 21/77 | 27.27% | 0.208 |
| Adaptive routing replay | 71/77 | 92.21% | 0.900 |

Logistic regression outperformed the tested LLM configurations on this sample. Training exposure was unequal. The classifier was fitted on 8,030 labeled BANKING77 examples, while the LLMs were prompted without equivalent task-specific training in this study. Prior exposure through LLM pretraining is unknown. The held-out sample contained just 77 examples, one per class.

The development-selected routing threshold was zero. Offline replay used the classical model for every example, so adaptive routing showed no added benefit. Invalid outputs count as incorrect. Historical macro-F1 confidence intervals were withdrawn. The table shows full-sample point estimates. [Methodology, results, and limitations](docs/BENCHMARKS.md#banking77-intent-study)

## Try it locally

Install Python 3.12 and [uv](https://docs.astral.sh/uv/). From the repository root, install the locked dependencies and start the simulated API.

```sh
uv sync --locked --extra agents --extra tracing --extra postgres --extra shared-agents --extra research
YIELDOPS_INFERENCE_BACKEND=simulated uv run --locked --no-sync uvicorn yieldops.api.main:app --host 127.0.0.1 --port 8000
```

Open [API docs](http://127.0.0.1:8000/docs) or check health with `curl -fsS http://127.0.0.1:8000/health`. The local development API permits anonymous access. [Security notes](docs/SECURITY.md)

Run the demo and tests from a second terminal in the same repository. The demo starts a temporary local API and uses simulated inference. PostgreSQL integration tests require a dedicated test database configured through `YIELDOPS_TEST_POSTGRES_DSN`.

```sh
uv run --locked --no-sync python -m scripts.run_release_demo
uv run --locked --no-sync pytest -q
```

## Measurement and deployment limits

- The local demo and the anomaly and forecasting fixtures use synthetic inputs. They do not establish real-world detection or forecasting effectiveness.
- Saved MLX runs and Anthropic smoke tests include measured latency. Cloud charges are estimated from reported token usage. The original MLX concurrency pattern remains unexplained and is unreliable pending reproduction. [Benchmarks](docs/BENCHMARKS.md)
- A short-lived single-server AWS staging deployment passed acceptance with one simulated inference request. Automatic teardown failed, and the operator corrected the helper and verified manual cleanup. The corrected automatic path has not been retested live. [AWS validation report](docs/AWS_STAGING_VALIDATION.md)

## Attribution

I designed the overall system architecture, defined the technical roadmap, carried out AWS staging and GPU benchmark sessions, reviewed the code, and manually verified experimental results. OpenAI Codex generated the initial implementation, which I subsequently reviewed, validated, refined, and improved through my own technical analysis and iterative development.

BANKING77 is credited to PolyAI and Casanueva et al. under CC BY 4.0. The benchmark notes describe how the data was transformed and evaluated. [Dataset attribution](docs/BENCHMARKS.md#banking77-intent-study)

Copyright 2026 Latthika Selvamurugan. The YieldOps source code is licensed under Apache 2.0. Third-party materials retain their own licenses. [License](LICENSE) · [Changelog](CHANGELOG.md)
