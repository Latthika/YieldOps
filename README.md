# YieldOps

YieldOps is an early-stage inference operations prototype for studying backend boundaries, request telemetry, workload profiling, transparent token-cost estimates, and simple forecasting/anomaly baselines.

## Current implementation

- FastAPI request API with a deterministic simulator as the default backend.
- Typed inference backend interface and optional OpenAI-compatible streaming adapter. The adapter is mock-tested and verified against a local MLX-LM model; model weights stay in a local ignored cache and are not included here.
- Prompt-free request telemetry with separate timing and token-count provenance.
- In-memory summary, per-minute/model/workload profile, anomaly, and user-rate-card cost-estimate endpoints.
- Standard-library Prometheus text endpoint at `/metrics`.
- Synthetic workload runner and reproducible synthetic forecasting/anomaly experiments.
- Aggregate-only fixed-label model-quality smoke test; current small-model score is poor and the synthetic set is not a representative benchmark.
- 28 automated unit and integration tests covering the simulator, adapter boundary, telemetry, forecasting/anomaly analysis, and classification-quality metrics.

This is an early prototype, not a production monitoring service. A small local model has been exercised on synthetic prompts; representative model-quality validation, GPU utilization, cloud costs, Grafana, OpenTelemetry, agents, optimizer, and deployment remain unimplemented. The concurrency experiment demonstrates a measured throughput/latency tradeoff, not production capacity. The test and experiment evidence is explicitly labeled in [`docs/EXPERIMENTS.md`](docs/EXPERIMENTS.md).

## Run locally

The project targets Python 3.12. Start with the isolated workspace environment:

```bash
uv sync --python 3.12 --group dev
PYTHONPATH=src uv run --frozen uvicorn yieldops.api.main:app --reload
```

Try simulated inference and the telemetry endpoints at `http://127.0.0.1:8000/docs`. Metrics are exposed at `/metrics`.

Run the synthetic HTTP workload in another terminal:

```bash
PYTHONPATH=src uv run --frozen python scripts/run_synthetic_workload.py \
  --base-url http://127.0.0.1:8000 --requests 100 --concurrency 4 \
  --pattern mixed --seed 42
```

Patterns are `mixed`, `classification`, and `bursty`. Client HTTP round-trip measurements and backend telemetry are reported separately.

Run tests and offline synthetic experiments:

```bash
./.venv/bin/python -m pytest -q
PYTHONPATH=src ./.venv/bin/python scripts/run_inprocess_benchmark.py --requests 100 --repetitions 3
PYTHONPATH=src ./.venv/bin/python scripts/run_milestone_experiments.py
```

## Optional compatible model server

A server must implement the OpenAI-compatible streaming chat completion endpoint expected by this adapter. Configure the API in its environment, then start it. Never commit an API key.

```bash
export YIELDOPS_INFERENCE_BACKEND=openai_compatible
export YIELDOPS_INFERENCE_BASE_URL=http://127.0.0.1:8001/v1
export YIELDOPS_INFERENCE_API_KEY=   # only if required
PYTHONPATH=src uv run --frozen uvicorn yieldops.api.main:app --reload
```

On the Apple Silicon development host, MLX-LM provides an OpenAI-compatible local server. Start the optional locally installed runtime in one terminal:

```bash
HF_HOME="$PWD/.cache/huggingface" mlx_lm.server \
  --model mlx-community/Qwen2.5-0.5B-Instruct-4bit \
  --host 127.0.0.1 --port 8080
```

Set `YIELDOPS_INFERENCE_BASE_URL=http://127.0.0.1:8080/v1` in the YieldOps API terminal. Then run the workload with `--model-name mlx-community/Qwen2.5-0.5B-Instruct-4bit --max-output-tokens 32`. Real local execution is recorded in [`docs/EXPERIMENTS.md`](docs/EXPERIMENTS.md); weights are excluded from this repository. See [`docs/MODELS_AND_ML.md`](docs/MODELS_AND_ML.md).

The optional MLX runtime and small model checkpoint are present only in the local workspace environment/cache. See [`docs/MODELS_AND_ML.md`](docs/MODELS_AND_ML.md) for scope and limitations.

## Learn the implementation

- [Architecture](docs/ARCHITECTURE.md)
- [Inference and telemetry](docs/INFERENCE_AND_TELEMETRY.md)
- [Data provenance](docs/DATASETS_AND_DATA_PROVENANCE.md)
- [Experiment results](docs/EXPERIMENTS.md)
- [Cost and workload evaluation](docs/OPTIMIZATION_AND_EVALUATION.md)

To reproduce the small local model quality smoke test, start the compatible server and API as above, then run `PYTHONPATH=src .venv/bin/python scripts/evaluate_model_quality.py`. The recorded Qwen 0.5B score is poor (4/24 correct on a small synthetic set); see [`docs/EXPERIMENTS.md`](docs/EXPERIMENTS.md). This test is a caution against equating successful requests with good answers.

Internal learning materials are maintained separately and are not part of the public repository.
