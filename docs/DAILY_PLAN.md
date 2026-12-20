# YieldOps daily engineering schedule

Plan for two focused hours per day. These are study exercises and verification commands. Read the implementation, explain the concept, and record your actual results. Some integration checks require optional dependencies or a local service. PostgreSQL tests skip without a test DSN. Docker and cluster execution require an authorized host.

Run commands from the project root after the README setup. Each targeted pytest check validates the existing implementation. Inspect the named file before running it. The application code is already present for these exercises.

## Day 1 — Inspect OS and CPU

**Objective** — Inspect OS and CPU.
**Time** — 2 hours.
**Technologies** — Environment and architecture; Python and the tools in the named files.
**Files to inspect** — `docs/TECH_STACK.md`.
**Implementation exercise** — Run uname -sm and compare the architecture with the hardware notes.
**Commands and tests** —  `uname -sm`.
**Expected output** — Version or system information, or a clear unavailable-tool message.
**Learning objective** — Explain why CPU architecture affects wheel compatibility.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 2 — Inspect Python and Git

**Objective** — Inspect Python and Git.
**Time** — 2 hours.
**Technologies** — Environment and architecture; Python and the tools in the named files.
**Files to inspect** — `pyproject.toml`.
**Implementation exercise** — Run python3 --version and git --version, then compare Python with .python-version.
**Commands and tests** —  `python3 --version && git --version`.
**Expected output** — Version or system information, or a clear unavailable-tool message.
**Learning objective** — Explain interpreter version constraints.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 3 — Inspect container availability

**Objective** — Inspect container availability.
**Time** — 2 hours.
**Technologies** — Environment and architecture; Python and the tools in the named files.
**Files to inspect** — `Dockerfile`.
**Implementation exercise** — Run docker --version if installed and inspect the image stages.
**Commands and tests** —  `docker --version` if Docker is installed.
**Expected output** — Version or system information, or a clear unavailable-tool message.
**Learning objective** — Explain the difference between a container CLI and daemon.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 4 — Choose the development backend

**Objective** — Choose the development backend.
**Time** — 2 hours.
**Technologies** — Environment and architecture; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/inference/simulator.py` and `tests/unit/test_simulator.py`.
**Implementation exercise** — Trace the simulator output and compare its synthetic timing with real elapsed time.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_simulator.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain why simulation is useful on Apple Silicon.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 5 — Map system boundaries

**Objective** — Map system boundaries.
**Time** — 2 hours.
**Technologies** — Environment and architecture; Python and the tools in the named files.
**Files to inspect** — `docs/ARCHITECTURE.md` and `tests/integration/test_inference_workflow.py`.
**Implementation exercise** — Trace the API, backend and telemetry store in the architecture.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/integration/test_inference_workflow.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Identify where a request crosses a network boundary.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 6 — Read typed contracts

**Objective** — Read typed contracts.
**Time** — 2 hours.
**Technologies** — Environment and architecture; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/common/schemas.py` and `tests/unit/test_simulator.py`.
**Implementation exercise** — Find the request limits and trace telemetry validation.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_simulator.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain how Pydantic rejects invalid inputs.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 7 — Inspect health endpoints

**Objective** — Inspect health endpoints.
**Time** — 2 hours.
**Technologies** — Environment and architecture; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/api/main.py` and `tests/unit/test_health.py`.
**Implementation exercise** — Compare /health with /ready and identify their dependency checks.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_health.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Distinguish liveness from readiness.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 8 — Trace simulated inference

**Objective** — Trace simulated inference.
**Time** — 2 hours.
**Technologies** — Environment and architecture; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/inference/simulator.py` and `tests/unit/test_simulator.py`.
**Implementation exercise** — Calculate the simulated token counts and timing formula for a short prompt.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_simulator.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Separate formula outputs from observed timings.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 9 — Inspect telemetry retention

**Objective** — Inspect telemetry retention.
**Time** — 2 hours.
**Technologies** — Environment and architecture; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/telemetry/store.py` and `tests/unit/test_telemetry_store.py`.
**Implementation exercise** — Find the retention bound and follow a record through the store.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_telemetry_store.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain why bounded retention matters.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 10 — Review the request path

**Objective** — Review the request path.
**Time** — 2 hours.
**Technologies** — Environment and architecture; Python and the tools in the named files.
**Files to inspect** — `tests/integration/test_inference_workflow.py` and `tests/integration/test_inference_workflow.py`.
**Implementation exercise** — Follow the integration test from HTTP request to telemetry summary.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/integration/test_inference_workflow.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain what an integration test adds.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 11 — Read the backend protocol

**Objective** — Read the backend protocol.
**Time** — 2 hours.
**Technologies** — Inference and telemetry; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/inference/backend.py` and `tests/unit/test_backend.py`.
**Implementation exercise** — Identify the interface shared by simulated and compatible backends.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_backend.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain dependency inversion.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 12 — Inspect streaming requests

**Objective** — Inspect streaming requests.
**Time** — 2 hours.
**Technologies** — Inference and telemetry; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/inference/openai_compatible.py` and `tests/unit/test_backend.py`.
**Implementation exercise** — Trace the streamed response loop and usage collection.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_backend.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain why streaming exposes first-token timing.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 13 — Inspect backend failures

**Objective** — Inspect backend failures.
**Time** — 2 hours.
**Technologies** — Inference and telemetry; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/inference/openai_compatible.py` and `tests/unit/test_backend.py`.
**Implementation exercise** — Find how exceptions become prompt-free failure telemetry.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_backend.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain why error details are redacted.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 14 — Calculate TTFT

**Objective** — Calculate TTFT.
**Time** — 2 hours.
**Technologies** — Inference and telemetry; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/inference/openai_compatible.py` and `tests/unit/test_backend.py`.
**Implementation exercise** — Locate the first-output timestamp and calculate elapsed time.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_backend.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Define time to first token.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 15 — Calculate TPOT

**Objective** — Calculate TPOT.
**Time** — 2 hours.
**Technologies** — Inference and telemetry; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/inference/openai_compatible.py` and `tests/unit/test_backend.py`.
**Implementation exercise** — Trace the output-token timing calculation and its missing-data case.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_backend.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain why TPOT needs token counts.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 16 — Track metric provenance

**Objective** — Track metric provenance.
**Time** — 2 hours.
**Technologies** — Inference and telemetry; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/common/schemas.py` and `tests/unit/test_backend.py`.
**Implementation exercise** — Compare measured and simulated fields in backend test fixtures.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_backend.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain why provenance changes interpretation.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 17 — Generate workloads

**Objective** — Generate workloads.
**Time** — 2 hours.
**Technologies** — Inference and telemetry; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/workload/generator.py` and `tests/unit/test_workload_generator.py`.
**Implementation exercise** — Trace the seeded request patterns and their categories.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_workload_generator.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain reproducible random seeds.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 18 — Measure client latency

**Objective** — Measure client latency.
**Time** — 2 hours.
**Technologies** — Inference and telemetry; Python and the tools in the named files.
**Files to inspect** — `scripts/run_synthetic_workload.py` and `tests/unit/test_concurrency_experiment.py`.
**Implementation exercise** — Find the client timing boundary and compare it with backend latency.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_concurrency_experiment.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Identify network overhead.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 19 — Inspect concurrent requests

**Objective** — Inspect concurrent requests.
**Time** — 2 hours.
**Technologies** — Inference and telemetry; Python and the tools in the named files.
**Files to inspect** — `scripts/run_concurrency_experiment.py` and `tests/unit/test_concurrency_experiment.py`.
**Implementation exercise** — Trace the concurrency bound and result aggregation.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_concurrency_experiment.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain why concurrency can increase tail latency.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 20 — Review local model evidence

**Objective** — Review local model evidence.
**Time** — 2 hours.
**Technologies** — Inference and telemetry; Python and the tools in the named files.
**Files to inspect** — `experiments/results/milestone_2_mlx_local_benchmark.json` and `tests/unit/test_inprocess_benchmark.py`.
**Implementation exercise** — Read the saved MLX report and compare its provenance with the simulator.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_inprocess_benchmark.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Distinguish a saved measurement from a new model run.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 21 — Read baseline methodology

**Objective** — Read baseline methodology.
**Time** — 2 hours.
**Technologies** — Inference and telemetry; Python and the tools in the named files.
**Files to inspect** — `docs/EXPERIMENTS.md` and `tests/unit/test_inprocess_benchmark.py`.
**Implementation exercise** — Compare in-process timing with the saved loopback model benchmark.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_inprocess_benchmark.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain why their throughput values differ.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 22 — Inspect Prometheus exposition

**Objective** — Inspect Prometheus exposition.
**Time** — 2 hours.
**Technologies** — Inference and telemetry; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/telemetry/prometheus.py` and `tests/unit/test_observability_assets.py`.
**Implementation exercise** — Trace request counters and latency histogram buckets.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_observability_assets.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain cumulative histogram buckets.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 23 — Read Grafana provisioning

**Objective** — Read Grafana provisioning.
**Time** — 2 hours.
**Technologies** — Inference and telemetry; Python and the tools in the named files.
**Files to inspect** — `dashboards/yieldops-inference.json` and `tests/unit/test_observability_assets.py`.
**Implementation exercise** — Map each panel query to an exported metric.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_observability_assets.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain how Grafana queries Prometheus.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 24 — Trace request spans

**Objective** — Trace request spans.
**Time** — 2 hours.
**Technologies** — Inference and telemetry; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/telemetry/tracing.py` and `tests/integration/test_tracing.py`.
**Implementation exercise** — Follow trace context through the API and backend.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/integration/test_tracing.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain parent and child spans.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 25 — Review scrape configuration

**Objective** — Review scrape configuration.
**Time** — 2 hours.
**Technologies** — Inference and telemetry; Python and the tools in the named files.
**Files to inspect** — `monitoring/prometheus.yml` and `tests/unit/test_observability_assets.py`.
**Implementation exercise** — Identify the scrape target and credential file.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_observability_assets.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain how scrape authentication works.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 26 — Review inference evidence

**Objective** — Review inference evidence.
**Time** — 2 hours.
**Technologies** — Cost and intelligence; Python and the tools in the named files.
**Files to inspect** — `docs/INFERENCE_AND_TELEMETRY.md` and `tests/integration/test_inference_workflow.py`.
**Implementation exercise** — Compare measured, simulated and unavailable fields in the request path.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/integration/test_inference_workflow.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain which measurements the local host cannot provide.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 27 — Profile retained requests

**Objective** — Profile retained requests.
**Time** — 2 hours.
**Technologies** — Cost and intelligence; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/workload/profiling.py` and `tests/unit/test_intelligence.py`.
**Implementation exercise** — Trace request counts and token statistics into the profile.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_intelligence.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain the retained sample boundary.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 28 — Group model usage

**Objective** — Group model usage.
**Time** — 2 hours.
**Technologies** — Cost and intelligence; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/workload/profiling.py` and `tests/unit/test_intelligence.py`.
**Implementation exercise** — Identify the grouping keys and missing token handling.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_intelligence.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain grouping by model.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 29 — Classify workload patterns

**Objective** — Classify workload patterns.
**Time** — 2 hours.
**Technologies** — Cost and intelligence; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/workload/patterns.py` and `tests/unit/test_workload_patterns.py`.
**Implementation exercise** — Calculate peak-to-mean and coefficient of variation for a fixture.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_workload_patterns.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain burst detection thresholds.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 30 — Inspect token distributions

**Objective** — Inspect token distributions.
**Time** — 2 hours.
**Technologies** — Cost and intelligence; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/workload/profiling.py` and `tests/unit/test_intelligence.py`.
**Implementation exercise** — Locate percentile calculations and count provenance.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_intelligence.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain why missing counts cannot be treated as zero.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 31 — Define token rates

**Objective** — Define token rates.
**Time** — 2 hours.
**Technologies** — Cost and intelligence; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/common/schemas.py` and `tests/unit/test_intelligence.py`.
**Implementation exercise** — Inspect the rate-card fields and units.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_intelligence.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain USD per thousand tokens.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 32 — Calculate token cost

**Objective** — Calculate token cost.
**Time** — 2 hours.
**Technologies** — Cost and intelligence; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/cost/attribution.py` and `tests/unit/test_intelligence.py`.
**Implementation exercise** — Trace priced failures and the cost per successful request.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_intelligence.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain why failed work still costs money.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 33 — Inspect GPU allocation

**Objective** — Inspect GPU allocation.
**Time** — 2 hours.
**Technologies** — Cost and intelligence; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/cost/infrastructure.py` and `tests/unit/test_infrastructure_cost.py`.
**Implementation exercise** — Calculate allocated, idle and unassigned cost from the fixture.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_infrastructure_cost.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain why unassigned cost may include missing attribution.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 34 — Test cost boundaries

**Objective** — Test cost boundaries.
**Time** — 2 hours.
**Technologies** — Cost and intelligence; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/cost/infrastructure.py` and `tests/integration/test_infrastructure_cost_api.py`.
**Implementation exercise** — Trace API validation for overlapping intervals.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/integration/test_infrastructure_cost_api.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain how overlap causes double counting.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 35 — Inspect recovery tools

**Objective** — Inspect recovery tools.
**Time** — 2 hours.
**Technologies** — Cost and intelligence; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/storage/sqlite_restore.py` and `tests/unit/test_sqlite_backup.py`.
**Implementation exercise** — Trace validation and rollback before restoring a database.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_sqlite_backup.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain why a restore requires a stopped service.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 36 — Inspect anomaly scoring

**Objective** — Inspect anomaly scoring.
**Time** — 2 hours.
**Technologies** — Cost and intelligence; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/evaluation/anomaly.py` and `tests/unit/test_intelligence.py`.
**Implementation exercise** — Calculate a rolling median and MAD score from test values.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_intelligence.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain why a robust baseline resists outliers.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 37 — Read demand data

**Objective** — Read demand data.
**Time** — 2 hours.
**Technologies** — Cost and intelligence; Python and the tools in the named files.
**Files to inspect** — `datasets/synthetic/workload_demand_hourly.csv` and `tests/unit/test_forecasting.py`.
**Implementation exercise** — Inspect timestamp spacing and the documented synthetic origin.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_forecasting.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain why timestamps must remain ordered.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 38 — Compare forecast baselines

**Objective** — Compare forecast baselines.
**Time** — 2 hours.
**Technologies** — Cost and intelligence; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/forecasting/baselines.py` and `tests/unit/test_forecasting.py`.
**Implementation exercise** — Trace last-value and seasonal-naive forecasts across a holdout.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_forecasting.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain time leakage.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 39 — Review fitted forecasting

**Objective** — Review fitted forecasting.
**Time** — 2 hours.
**Technologies** — Cost and intelligence; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/forecasting/regression.py` and `tests/unit/test_regression_forecast.py`.
**Implementation exercise** — Compare ridge forecasts with the saved seasonal baseline.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_regression_forecast.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain why a fitted model can perform worse.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 40 — Inspect capacity scenarios

**Objective** — Inspect capacity scenarios.
**Time** — 2 hours.
**Technologies** — Cost and intelligence; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/forecasting/capacity.py` and `tests/unit/test_capacity.py`.
**Implementation exercise** — Calculate backlog and required GPUs from supplied service rates.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_capacity.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain the fluid queue assumptions.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 41 — Design constraint checks

**Objective** — Design constraint checks.
**Time** — 2 hours.
**Technologies** — Optimization; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/agents/schemas.py` and `tests/unit/test_agent_tools.py`.
**Implementation exercise** — Identify quality, latency and error limits in the typed contract.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_agent_tools.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain hard constraints.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 42 — Read concurrency experiments

**Objective** — Read concurrency experiments.
**Time** — 2 hours.
**Technologies** — Optimization; Python and the tools in the named files.
**Files to inspect** — `scripts/run_concurrency_experiment.py` and `tests/unit/test_concurrency_experiment.py`.
**Implementation exercise** — Trace warmup, repetitions and client timing.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_concurrency_experiment.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain why trials are repeated.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 43 — Review baseline throughput

**Objective** — Review baseline throughput.
**Time** — 2 hours.
**Technologies** — Optimization; Python and the tools in the named files.
**Files to inspect** — `experiments/results/milestone_4_concurrency.json` and `tests/unit/test_concurrency_optimizer.py`.
**Implementation exercise** — Read concurrency-one trial results and compare their medians.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_concurrency_optimizer.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain throughput units.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 44 — Compare concurrency two

**Objective** — Compare concurrency two.
**Time** — 2 hours.
**Technologies** — Optimization; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/optimizer/concurrency.py` and `tests/unit/test_concurrency_optimizer.py`.
**Implementation exercise** — Find how the analyzer handles candidate measurements.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_concurrency_optimizer.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain a nonmonotonic throughput result.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 45 — Compare concurrency four

**Objective** — Compare concurrency four.
**Time** — 2 hours.
**Technologies** — Optimization; Python and the tools in the named files.
**Files to inspect** — `experiments/results/milestone_4_concurrency.md` and `tests/unit/test_concurrency_optimizer.py`.
**Implementation exercise** — Compare concurrency one and four using saved P95 and throughput.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_concurrency_optimizer.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain the latency-throughput tradeoff.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 46 — Read percentile calculation

**Objective** — Read percentile calculation.
**Time** — 2 hours.
**Technologies** — Optimization; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/workload/generator.py` and `tests/unit/test_workload_generator.py`.
**Implementation exercise** — Trace nearest_rank on a small ordered sample.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_workload_generator.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain P95 versus mean latency.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 47 — Inspect Pareto selection

**Objective** — Inspect Pareto selection.
**Time** — 2 hours.
**Technologies** — Optimization; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/agents/tools.py` and `tests/unit/test_agent_tools.py`.
**Implementation exercise** — Trace dominance checks and tie-breaking among feasible candidates.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_agent_tools.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain a Pareto frontier.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 48 — Read classification metrics

**Objective** — Read classification metrics.
**Time** — 2 hours.
**Technologies** — Optimization; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/evaluation/classification.py` and `tests/unit/test_classification_evaluation.py`.
**Implementation exercise** — Calculate accuracy and macro-F1 for a small confusion matrix.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_classification_evaluation.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain how invalid outputs affect quality.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 49 — Inspect task metrics

**Objective** — Inspect task metrics.
**Time** — 2 hours.
**Technologies** — Optimization; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/evaluation/task_metrics.py` and `tests/unit/test_task_metrics.py`.
**Implementation exercise** — Compare exact fields, token overlap and normalized answer matching.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_task_metrics.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain why HTTP success differs from task success.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 50 — Match benchmark evidence

**Objective** — Match benchmark evidence.
**Time** — 2 hours.
**Technologies** — Optimization; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/optimizer/task_comparison.py` and `tests/unit/test_task_comparison.py`.
**Implementation exercise** — Trace dataset hashes and generation settings in matched reports.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_task_comparison.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain why unmatched experiments mislead.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 51 — Inspect quality gates

**Objective** — Inspect quality gates.
**Time** — 2 hours.
**Technologies** — Optimization; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/optimizer/matched_sweep.py` and `tests/unit/test_matched_sweep_analysis.py`.
**Implementation exercise** — Find the conditions that withhold a candidate.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_matched_sweep_analysis.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain why a fast model can fail the gate.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 52 — Test provenance rejection

**Objective** — Test provenance rejection.
**Time** — 2 hours.
**Technologies** — Optimization; Python and the tools in the named files.
**Files to inspect** — `scripts/run_task_quality_sweep.py` and `tests/unit/test_task_sweep.py`.
**Implementation exercise** — Trace the unknown provenance path for zero verified responses.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_task_sweep.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain the difference between evidence and declarations.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 53 — Review routing studies

**Objective** — Review routing studies.
**Time** — 2 hours.
**Technologies** — Optimization; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/optimizer/routing.py` and `tests/unit/test_routing.py`.
**Implementation exercise** — Compare always-cheap, always-strong and threshold policies.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_routing.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain paired outcomes.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 54 — Plan serving configurations

**Objective** — Plan serving configurations.
**Time** — 2 hours.
**Technologies** — Optimization; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/optimizer/serving_grid.py` and `tests/unit/test_serving_grid.py`.
**Implementation exercise** — Enumerate the fixture grid and identify unsupported configurations.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_serving_grid.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain why a candidate plan needs a measured benchmark.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 55 — Review negative results

**Objective** — Review negative results.
**Time** — 2 hours.
**Technologies** — Optimization; Python and the tools in the named files.
**Files to inspect** — `experiments/results/mlx_task_provenance_decision.json` and `tests/unit/test_portfolio_demo.py`.
**Implementation exercise** — Read the rejection reasons and identify missing cost evidence.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_portfolio_demo.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain why no recommendation is valid.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 56 — Define agent state

**Objective** — Define agent state.
**Time** — 2 hours.
**Technologies** — Agent engineering; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/agents/workflow.py` and `tests/unit/test_agent_workflow.py`.
**Implementation exercise** — Trace the state fields passed between graph nodes.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_agent_workflow.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain a state reducer.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 57 — Read profiling tool

**Objective** — Read profiling tool.
**Time** — 2 hours.
**Technologies** — Agent engineering; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/agents/tools.py` and `tests/unit/test_agent_tools.py`.
**Implementation exercise** — Trace the deterministic workload profile tool.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_agent_tools.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain why tools should have bounded inputs.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 58 — Read diagnostic hypotheses

**Objective** — Read diagnostic hypotheses.
**Time** — 2 hours.
**Technologies** — Agent engineering; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/agents/diagnostics.py` and `tests/unit/test_diagnostic_hypotheses.py`.
**Implementation exercise** — Compare signal correlations and the root-cause caveat.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_diagnostic_hypotheses.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain correlation versus causation.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 59 — Read candidate evaluation

**Objective** — Read candidate evaluation.
**Time** — 2 hours.
**Technologies** — Agent engineering; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/agents/tools.py` and `tests/unit/test_agent_tools.py`.
**Implementation exercise** — Trace rejection reasons before ranking.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_agent_tools.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain why constraints precede optimization.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 60 — Review benchmark verification

**Objective** — Review benchmark verification.
**Time** — 2 hours.
**Technologies** — Agent engineering; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/agents/benchmark_tools.py` and `tests/unit/test_benchmark_tools.py`.
**Implementation exercise** — Trace the allowlisted comparison tool and its inputs.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_benchmark_tools.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain why arithmetic stays deterministic.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 61 — Trace graph transitions

**Objective** — Trace graph transitions.
**Time** — 2 hours.
**Technologies** — Agent engineering; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/agents/workflow.py` and `tests/unit/test_agent_workflow.py`.
**Implementation exercise** — Map the conditional edge when no candidate is feasible.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_agent_workflow.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain conditional routing.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 62 — Inspect approval interrupts

**Objective** — Inspect approval interrupts.
**Time** — 2 hours.
**Technologies** — Agent engineering; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/agents/workflow.py` and `tests/unit/test_agent_workflow.py`.
**Implementation exercise** — Find the interrupt payload and the resumed decision.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_agent_workflow.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain human-in-the-loop execution.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 63 — Read token handling

**Objective** — Read token handling.
**Time** — 2 hours.
**Technologies** — Agent engineering; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/agents/service.py` and `tests/unit/test_agent_workflow.py`.
**Implementation exercise** — Trace token generation and digest storage.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_agent_workflow.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain capability tokens.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 64 — Inspect approval API

**Objective** — Inspect approval API.
**Time** — 2 hours.
**Technologies** — Agent engineering; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/api/main.py` and `tests/integration/test_agent_api.py`.
**Implementation exercise** — Follow the reviewer role check and approval response.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/integration/test_agent_api.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain reviewer identity matching.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 65 — Review checkpoints

**Objective** — Review checkpoints.
**Time** — 2 hours.
**Technologies** — Agent engineering; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/agents/service.py` and `tests/unit/test_agent_storage_config.py`.
**Implementation exercise** — Compare memory, SQLite and PostgreSQL selection.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_agent_storage_config.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain checkpoint persistence.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 66 — Inspect restart recovery

**Objective** — Inspect restart recovery.
**Time** — 2 hours.
**Technologies** — Agent engineering; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/agents/service.py` and `tests/unit/test_agent_workflow.py`.
**Implementation exercise** — Trace idempotent retry after a failed result save.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_agent_workflow.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain why retries need durable state.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 67 — Inspect shared approvals

**Objective** — Inspect shared approvals.
**Time** — 2 hours.
**Technologies** — Agent engineering; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/agents/service.py` and `tests/integration/test_postgres_agents.py`.
**Implementation exercise** — Read the concurrent approval test and its database prerequisite.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/integration/test_postgres_agents.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain serialization across service instances.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 68 — Review model comparison

**Objective** — Review model comparison.
**Time** — 2 hours.
**Technologies** — Agent engineering; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/agents/benchmark_tools.py` and `tests/unit/test_agent_task_comparison.py`.
**Implementation exercise** — Trace revision matching before approval.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_agent_task_comparison.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain why model names alone are insufficient.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 69 — Review agent policy cases

**Objective** — Review agent policy cases.
**Time** — 2 hours.
**Technologies** — Agent engineering; Python and the tools in the named files.
**Files to inspect** — `scripts/evaluate_agent_policy.py` and `tests/integration/test_agent_policy_evaluation.py`.
**Implementation exercise** — Compare expected and actual outcomes for the five fixtures.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/integration/test_agent_policy_evaluation.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain the limits of synthetic policy evidence.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 70 — Review agent limitations

**Objective** — Review agent limitations.
**Time** — 2 hours.
**Technologies** — Agent engineering; Python and the tools in the named files.
**Files to inspect** — `docs/AGENT_DESIGN.md` and `tests/unit/test_agent_workflow.py`.
**Implementation exercise** — List actions the graph cannot execute and what approval records.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_agent_workflow.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain least privilege in orchestration.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 71 — Read container stages

**Objective** — Read container stages.
**Time** — 2 hours.
**Technologies** — Production engineering; Python and the tools in the named files.
**Files to inspect** — `Dockerfile` and `tests/unit/test_container_smoke.py`.
**Implementation exercise** — Trace dependency installation and runtime copying.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_container_smoke.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain multi-stage builds.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 72 — Inspect runtime identity

**Objective** — Inspect runtime identity.
**Time** — 2 hours.
**Technologies** — Production engineering; Python and the tools in the named files.
**Files to inspect** — `Dockerfile` and `tests/unit/test_container_smoke.py`.
**Implementation exercise** — Locate the non-root user and read-only smoke settings.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_container_smoke.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain privilege reduction.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 73 — Read Compose networking

**Objective** — Read Compose networking.
**Time** — 2 hours.
**Technologies** — Production engineering; Python and the tools in the named files.
**Files to inspect** — `compose.yaml` and `tests/unit/test_observability_assets.py`.
**Implementation exercise** — Map service names, ports and volumes.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_observability_assets.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain container DNS.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 74 — Review readiness

**Objective** — Review readiness.
**Time** — 2 hours.
**Technologies** — Production engineering; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/api/main.py` and `tests/unit/test_readiness.py`.
**Implementation exercise** — Compare dependency checks with the liveness route.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_readiness.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain readiness failures.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 75 — Inspect CI checks

**Objective** — Inspect CI checks.
**Time** — 2 hours.
**Technologies** — Production engineering; Python and the tools in the named files.
**Files to inspect** — `.github/workflows/ci.yml` and `tests/unit/test_container_smoke.py`.
**Implementation exercise** — Trace test and container job steps and their prerequisites.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_container_smoke.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain CI evidence boundaries.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 76 — Review authorization

**Objective** — Review authorization.
**Time** — 2 hours.
**Technologies** — Production engineering; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/api/security.py` and `tests/unit/test_api_security.py`.
**Implementation exercise** — Trace principal roles and secret-file validation.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_api_security.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain least-privilege roles.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 77 — Inspect request logging

**Objective** — Inspect request logging.
**Time** — 2 hours.
**Technologies** — Production engineering; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/api/request_logging.py` and `tests/integration/test_request_logging.py`.
**Implementation exercise** — Identify logged fields and redaction boundaries.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/integration/test_request_logging.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain structured logs.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 78 — Inspect shared rate limits

**Objective** — Inspect shared rate limits.
**Time** — 2 hours.
**Technologies** — Production engineering; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/api/shared_rate_limit.py` and `tests/unit/test_shared_rate_limit.py`.
**Implementation exercise** — Trace a fixed-window budget and concurrent updates.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_shared_rate_limit.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain atomic shared limits.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 79 — Review backup safety

**Objective** — Review backup safety.
**Time** — 2 hours.
**Technologies** — Production engineering; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/storage/sqlite_backup.py` and `tests/unit/test_sqlite_backup.py`.
**Implementation exercise** — Trace the online snapshot and integrity checks.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_sqlite_backup.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain consistent snapshots.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 80 — Read recovery drill

**Objective** — Read recovery drill.
**Time** — 2 hours.
**Technologies** — Production engineering; Python and the tools in the named files.
**Files to inspect** — `scripts/run_recovery_drill.py` and `tests/integration/test_recovery_drill.py`.
**Implementation exercise** — Trace temporary process shutdown, restore and approval replay.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/integration/test_recovery_drill.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain why recovery needs an application check.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 81 — Review monitoring assets

**Objective** — Review monitoring assets.
**Time** — 2 hours.
**Technologies** — Production engineering; Python and the tools in the named files.
**Files to inspect** — `monitoring/yieldops-alerts.yml` and `tests/unit/test_observability_assets.py`.
**Implementation exercise** — Read example alert thresholds and their data sources.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_observability_assets.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain alert evaluation windows.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 82 — Review tracing deployment

**Objective** — Review tracing deployment.
**Time** — 2 hours.
**Technologies** — Production engineering; Python and the tools in the named files.
**Files to inspect** — `compose.tracing.yaml` and `tests/integration/test_tracing.py`.
**Implementation exercise** — Trace OTLP configuration and identify unverified container behavior.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/integration/test_tracing.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain trace export boundaries.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 83 — Audit acceptance evidence

**Objective** — Audit acceptance evidence.
**Time** — 2 hours.
**Technologies** — Finalization; Python and the tools in the named files.
**Files to inspect** — `docs/FINAL_ACCEPTANCE_REVIEW.md` and `tests/unit/test_release_verifier.py`.
**Implementation exercise** — Map acceptance criteria to evidence and identify open requirements.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_release_verifier.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain what an acceptance audit proves.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 84 — Review benchmark integrity

**Objective** — Review benchmark integrity.
**Time** — 2 hours.
**Technologies** — Finalization; Python and the tools in the named files.
**Files to inspect** — `src/yieldops/optimizer/task_comparison.py` and `tests/unit/test_task_comparison.py`.
**Implementation exercise** — Check matching rules and cost assumptions against a saved report.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_task_comparison.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain why estimates need rate sources.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 85 — Review security boundaries

**Objective** — Review security boundaries.
**Time** — 2 hours.
**Technologies** — Finalization; Python and the tools in the named files.
**Files to inspect** — `docs/SECURITY.md` and `tests/unit/test_api_security.py`.
**Implementation exercise** — Map credential handling and remaining production controls.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_api_security.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain the threat boundary.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 86 — Review deployment limitations

**Objective** — Review deployment limitations.
**Time** — 2 hours.
**Technologies** — Finalization; Python and the tools in the named files.
**Files to inspect** — `deploy/kubernetes/deployment.yaml` and `tests/unit/test_kubernetes_assets.py`.
**Implementation exercise** — Inspect probes, resource limits and secret mounts.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_kubernetes_assets.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain what manifest rendering cannot prove.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 87 — Review architecture

**Objective** — Review architecture.
**Time** — 2 hours.
**Technologies** — Finalization; Python and the tools in the named files.
**Files to inspect** — `docs/ARCHITECTURE.md` and `tests/integration/test_inference_workflow.py`.
**Implementation exercise** — Trace an inference and an approval through the architecture.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/integration/test_inference_workflow.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain the data and control flows.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 88 — Run technical demonstration

**Objective** — Run technical demonstration.
**Time** — 2 hours.
**Technologies** — Finalization; Python and the tools in the named files.
**Files to inspect** — `scripts/run_portfolio_demo.py` and `tests/unit/test_portfolio_demo.py`.
**Implementation exercise** — Read the demo and run the documented local demonstration separately with loopback access.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_portfolio_demo.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain the withheld recommendation.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 89 — Prepare interview evidence

**Objective** — Prepare interview evidence.
**Time** — 2 hours.
**Technologies** — Finalization; Python and the tools in the named files.
**Files to inspect** — `docs/RESUME_EVIDENCE.md` and `tests/unit/test_portfolio_report.py`.
**Implementation exercise** — Trace each résumé claim to its report and state its limits.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_portfolio_report.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain a measured result in your own words.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.

## Day 90 — Review release hygiene

**Objective** — Review release hygiene.
**Time** — 2 hours.
**Technologies** — Finalization; Python and the tools in the named files.
**Files to inspect** — `scripts/verify_release_candidate.py` and `tests/unit/test_release_verifier.py`.
**Implementation exercise** — Inspect manifest verification and the release diff before requesting publication approval.
**Commands and tests** — `uv run --locked --extra agents --extra tracing --extra postgres --extra shared-agents pytest -q tests/unit/test_release_verifier.py`.
**Expected output** — The targeted check passes when its prerequisites are available.
**Learning objective** — Explain why a local candidate still needs release approval.
**Definition of done** — Explain the code or tool, record the command result and any skipped checks, and identify the next dependency.
