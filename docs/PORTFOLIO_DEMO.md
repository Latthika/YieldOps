# Local technical demonstration

## Preparation

Use Python 3.12 and the locked environment. Install the optional agent and tracing dependencies with `uv sync --locked --extra agents --extra tracing`. The demonstration starts a temporary loopback API and uses temporary SQLite databases. It requires no cloud account or model download.

## Demonstration

Run `uv run --locked --extra agents --extra tracing python -m scripts.run_portfolio_demo`.

The routing section compares policies over constructed paired outcomes. The agent section checks five synthetic policy scenarios. The recovery section starts and stops the API, backs up and restores its databases, and resumes a paused review. The demonstration never changes infrastructure.

The saved benchmark review compares local MLX concurrency trials on synthetic tasks. It uses illustrative limits and withholds a recommendation because task quality and cost evidence do not meet the requirements. The demo reads the saved report without starting a model server.

The report also summarizes the saved local agent gate verification. Eight
requests succeeded, but two answers were correct, so approval was blocked.
It prints an illustrative vLLM argument vector for manual review. The example
model and revision are placeholders and the demo never launches vLLM.

For an interactive API, run `uv run --locked --extra agents uvicorn yieldops.api.main:app --host 127.0.0.1 --port 8000` and visit `http://127.0.0.1:8000/docs`. Submit an inference request and inspect the telemetry summary. The default backend is simulated. Stop the API before starting another service on the same port.

## Presenting the evidence

Show the saved MLX benchmark and concurrency reports in `experiments/results/`. Explain that these were local Apple Silicon measurements on synthetic prompts. Treat the original concurrency result as unreliable until reproduced. The quality smoke test scored 4/24, so the checkpoint is unsuitable for the tested classification task. The routing study uses hypothetical rates and constructed outcomes. No production savings or GPU utilization results are available. [Benchmark limits](BENCHMARKS.md#local-mlx-measurements)

The native service checks are in `scripts/verify_prometheus_scrape.py`, `scripts/verify_grafana_provisioning.py` and `scripts/verify_jaeger_tracing.py`. Compose startup remains unverified. Native Grafana browser rendering passed with synthetic traffic.

An optional MLflow REST exporter can record aggregate routing metrics to a configured tracking server. The HTTP contract is mock-tested and a native MLflow 3.14.0 integration check passed. See `scripts/verify_mlflow_tracking.py` for the check.

## Clean setup verification

The documented minimal agent and tracing setup and portfolio demo passed from a clean local copy using the offline dependency cache. The demo reported five of five synthetic policy cases passed, one restored telemetry request and a rejected restored approval. No infrastructure changes were performed.

Run `uv run python -m scripts.verify_wheel` to build and install a wheel in a temporary directory and check simulator inference. This requires uv and access to the build dependencies or a populated cache. CI runs the demo and wheel smoke test.

For the request-to-review walkthrough run `uv run --locked --extra agents python -m scripts.run_release_demo`. It uses a simulated backend and synthetic policy evidence, and records a rejection after explicit synthetic opt-in.
