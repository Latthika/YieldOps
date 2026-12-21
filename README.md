# YieldOps

YieldOps is a local AI inference operations prototype. It compares serving configurations against latency, reliability, quality and cost constraints, and records a human decision before any future action. It helps explain why a faster configuration may still be unsuitable.

## Architecture

```mermaid
flowchart LR
  C[Client] --> A[FastAPI and role checks]
  A --> B[Simulator or streaming adapter]
  B --> T[Provenance-labeled telemetry]
  T --> S[Memory / SQLite / PostgreSQL]
  S --> W[Workload and cost analysis]
  W --> G[LangGraph policy review]
  E[Candidate and benchmark evidence] --> G
  G --> H[Human decision record]
  T --> O[Prometheus / optional tracing]
```

## Implemented capabilities

- FastAPI inference with a deterministic simulator and optional OpenAI-compatible streaming adapter.
- Prompt-free latency, token and workload telemetry with explicit provenance. SQLite and PostgreSQL persistence, backup and recovery.
- Cost allocation from supplied rates, synthetic forecasting and anomaly baselines, constrained candidate evaluation and routing studies.
- LangGraph review with durable checkpoints and role-scoped approval. Approval records intent and cannot execute infrastructure changes.
- Prometheus metrics, optional OpenTelemetry tracing, dashboards, container and Kubernetes templates. Kubernetes deployment remains unverified.

## Local setup

Install Python 3.12 and [uv](https://docs.astral.sh/uv/). From the repository root run

```bash
uv sync --locked --all-groups --extra agents --extra tracing --extra postgres --extra shared-agents
uv run --locked --extra agents uvicorn yieldops.api.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/docs for the API. The default backend simulates timings. Stop the server with Ctrl+C.

## Portfolio demonstration

```bash
uv run --locked --extra agents python -m scripts.run_release_demo
uv run --locked --extra agents --extra tracing python -m scripts.run_portfolio_demo
```

The first command starts a temporary loopback API, sends an inference request, reports latency and token telemetry, profiles the workload and estimates cost from example rates. It shows a blocked assessment, then explicitly opts into a synthetic policy fixture to show a recommendation and human rejection. Candidate evidence labels in this fixture are test inputs. No real model measurements or infrastructure changes occur. The second command reviews saved benchmarks and exercises recovery. Both stop their temporary services.

## Benchmark evidence

A historical local Apple M4 MLX-LM study completed 270 synthetic requests. Median trial throughput increased from 4.665 to 11.160 requests/s between concurrency 1 and 4, while median trial client P95 increased from 311.89 to 551.81 ms. A saved agent smoke run completed 8 requests with 2 correct and blocked approval. These results do not establish production capacity or savings. Both successful and unsuccessful reports and configurations are retained in [experiments](experiments/).

## Testing and reliability

```bash
uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q
uv run --locked ruff check src tests scripts
uv run --locked ruff format --check src tests scripts
```

PostgreSQL integration tests require a disposable database DSN in `YIELDOPS_TEST_POSTGRES_DSN`; otherwise those tests skip. Local tests cover API contracts, policy gates, checkpoint recovery and storage. See [acceptance review](docs/FINAL_ACCEPTANCE_REVIEW.md) for scope.

## Security

The development default can allow anonymous access. Bind locally. Configure named bearer principals and roles for protected routes, use TLS and managed identity for deployment, and protect checkpoint databases and mounted secrets. See [security guidance](docs/SECURITY.md).

## Limitations and roadmap

Synthetic datasets and hypothetical rates are not representative production evidence. Docker build, container smoke and Prometheus rule checks passed in v0.1 GitHub CI. Kubernetes and NVIDIA runtime acceptance remain unverified. Real billing, managed identity and production operations require separate validation. The v0.2 release includes native Anthropic integration. The v0.3 intent evaluation used 77 held-out examples and favored the classical classifier on this task. GPU benchmarking and authorized deployment remain future work.

## Technical references

[Architecture](docs/ARCHITECTURE.md) · [Agent design](docs/AGENT_DESIGN.md) · [Data provenance](docs/DATASETS_AND_DATA_PROVENANCE.md) · [Models](docs/MODELS_AND_ML.md) · [Experiments](docs/EXPERIMENTS.md) · [Runbook](docs/RUNBOOK.md) · [Résumé evidence](docs/RESUME_EVIDENCE.md)

## v0.2 cloud inference preview

The native Claude Messages adapter supports streaming and JSON responses, provider token usage, timing, experiment labels and estimated cost. Offline tests use mocked provider responses. Live streaming and nonstreaming schema smoke tests passed on Claude Haiku 4.5. A model and spending cap require approval before running the benchmark. See the [cloud inference learning guide](docs/LEARNING_GUIDE_CLOUD_INFERENCE.md).

The v0.2 [release review](docs/V0_2_RELEASE_REVIEW.md) records successful live streaming and nonstreaming schema smoke tests, the earlier prompt-only failure and remaining limitations. The measurements do not establish production performance.


## v0.3 intent evaluation

YieldOps compared logistic regression, a local Qwen LLM and cloud Claude Haiku on matched BANKING77 intent examples. On 77 held-out examples, logistic regression answered 71 correctly, Claude 58 and Qwen 21. The development-selected routing policy used logistic regression for every example, with no cloud fallback. It provided no additional benefit over always-classical.

These results apply to this small task sample. Routing was evaluated by offline replay. Estimated cloud spending in the replay does not establish operational savings. Local hardware and energy costs remain unmeasured.

See the [evaluation review](docs/V03_EVALUATION_REVIEW.md), [protocol](docs/V03_PROTOCOL.md), [corrected results](experiments/quality_v03/results/live_review_v2.json) and [learning guide](docs/LEARNING_GUIDE_V03.md).

The [statistical amendment](docs/V03_STATISTICAL_AMENDMENT.md) invalidates the original macro-F1 intervals. Point scores remain unchanged. Each held-out class has one example, so uncertainty estimates are exploratory.
