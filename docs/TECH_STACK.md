# Technology Stack

| Technology | Purpose | Status |
|---|---|---|
| Python 3.12 | Application and experiments | Active; `.python-version` pins 3.12 and the workspace environment reports 3.12.16. |
| FastAPI / Uvicorn | HTTP API and local ASGI server | Active. |
| Pydantic 2 | Validated requests, telemetry, rate cards, and response schemas | Direct runtime dependency. |
| HTTPX | Runtime OpenAI-compatible adapter; async synthetic workload client | Runtime dependency; test/mock transport is used in tests. |
| pytest / HTTPX | Unit and TestClient/in-process integration tests | Development dependencies. |
| Python standard library | Async dispatch, threading, timing, percentiles, median/MAD, synthetic data, forecasting, JSON/CSV | Used directly. |
| Prometheus + Grafana | Optional Compose profile, scrape config, provisioned dashboard | Configured locally; container scrape and dashboard rendering are unverified because Docker is unavailable. |
| MLX / MLX-LM | Optional Apple Silicon real-model runtime | MLX 0.33.0 / MLX-LM 0.32.2 installed in workspace environment; model cached locally and excluded from package/public repo; live run verified. |
| NVIDIA CUDA / vLLM | NVIDIA GPU inference | Not available on this Apple Silicon host; remote GPU host not provisioned. |
| PostgreSQL | Shared telemetry | Optional Psycopg store; PostgreSQL 16.2 concurrent retention and reopen test passed. |
| OpenTelemetry / Jaeger | Distributed tracing | Optional OTLP export; native Jaeger verification passed. |
| LangGraph / agents | Optional `agents` extra (`uv sync --extra agents`) | Five-role assessment workflow with human approval pause; no infrastructure execution tools. |
| LangGraph SQLite checkpointer | Included in optional `agents` extra | In-memory by default; optional single-host durable checkpoints and idempotent same-decision approvals. SQLite stores token digests and decision/results. Not encrypted or multi-host. |
| Docker / Compose | Local deployment template | Multi-stage image and loopback-only hardened Compose config; image build is not verified because Docker is unavailable on the authoring host. |
| SQLite | Python standard library | Optional bounded persistent telemetry store; configured through `YIELDOPS_TELEMETRY_DB_PATH`; local, single-host storage. |
| SQLite online backup API | Python standard library | `scripts/backup_sqlite.py` creates integrity-checked snapshots without copying live WAL files directly. No schedule or off-host replication is configured. |
| Ruff | Pinned development dependency `ruff==0.17.7` | Lint and format checks in local development and GitHub Actions CI. |
| Report-driven optimizer | Python standard library | Deterministic performance frontier and explicit-constraint assessment of saved reports; no experiment execution or infrastructure changes. |
| Rate limiter | Python standard library + ASGI middleware | Optional single-process fixed-window request counter; direct client address only. |
| Docker / Kubernetes | Deployment | Docker unavailable on host; Kubernetes manifests rendered with kubectl 1.35.0. Cluster admission and deployment remain unverified. |

`pyproject.toml` lists FastAPI, HTTPX, Pydantic, and Uvicorn as core runtime dependencies, with MLX-LM in the optional `mlx` extra. `uv.lock` pins the resolved tree; pytest is a development dependency. PostgreSQL and tracing are optional extras. GPU text parsing uses the standard library. Optional local observability images are pinned to Prometheus v3.17.0 and Grafana v13.4.0; their current configuration is documented in the [official Prometheus](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) and [Grafana provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/) references.

Optional LangGraph PostgreSQL checkpointing uses the `shared-agents` extra. Local PostgreSQL integration verifies shared approvals and recovery.

The optional PostgreSQL rate-limit store coordinates fixed-window budgets across replicas. It requires the `postgres` extra.

Native vLLM gauge names and dashboard queries were checked against the [vLLM metrics reference](https://docs.vllm.ai/en/stable/usage/metrics/) and Promtool fixtures. Live vLLM remains unverified.
