# YieldOps

YieldOps is an inference operations prototype for comparing model configurations under quality, latency, reliability and cost constraints. It records provenance-aware telemetry and supports human review of recommendations.

## Architecture

```mermaid
flowchart LR
  C[Client] --> A[FastAPI]
  A --> B[Inference adapters]
  B --> T[Telemetry storage]
  T --> W[Workload and cost analysis]
  W --> G[Policy review]
  G --> H[Human decision]
  T --> P[Prometheus]
```

The default backend is a deterministic simulator. Optional adapters support OpenAI-compatible streaming and native Anthropic inference. SQLite and PostgreSQL storage, LangGraph review, metrics and deployment templates are available. See [architecture](docs/ARCHITECTURE.md).

## Run locally

Install Python 3.12 and [uv](https://docs.astral.sh/uv/), then run

```sh
uv sync --locked --extra agents --extra tracing --extra postgres --extra shared-agents
uv run --locked --extra agents uvicorn yieldops.api.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/docs` for the API. The development default permits anonymous access. Bind locally and review [security](docs/SECURITY.md) before exposing the service.

## Demonstrate and test

```sh
uv run --locked --extra agents --extra tracing python -m scripts.run_portfolio_demo
uv run --locked --extra agents python -m scripts.run_release_demo
uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q
uv run --locked ruff check src tests scripts
uv run --locked ruff format --check src tests scripts
```

The demos use synthetic fixtures and temporary local services. PostgreSQL integration tests require a disposable `YIELDOPS_TEST_POSTGRES_DSN`.

## Experimental evidence

On 77 held-out BANKING77 examples, logistic regression scored 71/77, Claude Haiku 58/77 and local Qwen 0.5B 21/77. The development-selected policy used the classical model throughout. Offline routing replay had zero fallbacks and matched the classical baseline. One example per class limits generalization. Estimated cloud token costs exclude local hardware and energy.

The project also records local MLX concurrency trials, synthetic forecasting and cloud integration smoke tests. See [benchmarks](docs/BENCHMARKS.md) for methodology, negative results and limitations.

## Operations

[AWS staging foundation](docs/AWS_STAGING.md) · [Deployment](docs/DEPLOYMENT.md) · [Runbook](docs/RUNBOOK.md) · [Security](docs/SECURITY.md) · [Changelog](CHANGELOG.md)

Container smoke tests run in CI. Kubernetes deployment, NVIDIA performance and production identity remain unverified. Approval records intent and cannot execute infrastructure changes.
