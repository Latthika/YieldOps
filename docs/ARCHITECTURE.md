# YieldOps Architecture

## Implemented components

```mermaid
flowchart LR
    W[Workload CLI] -->|HTTP JSON| API[FastAPI]
    API --> CONTRACT[Pydantic contracts]
    API --> LOGS[Structured request event and X-Request-ID]
    API --> LIMIT[Optional fixed-window limiter]
    API -->|asyncio.to_thread| PORT[InferenceBackend protocol]
    PORT --> SIM[Deterministic simulator]
    PORT -. optional endpoint .-> OA[OpenAI-compatible streaming server]
    SIM --> TEL[Prompt-free request telemetry]
    OA --> TEL
    TEL --> STORE[Memory / SQLite / PostgreSQL]
    TEL --> METRICS[Prometheus text exporter]
    STORE --> SUMMARY[Summary / profile / anomaly / cost routes]
    STORE -. synthetic experiment .-> FORECAST[Forecast baselines]
    STORE --> GRAPH[Five-role LangGraph assessment]
    GRAPH --> TOOLS[Deterministic profile, diagnose, optimize, verify]
    GRAPH --> PAUSE[Human approval interrupt]
    GRAPH -. optional narratives .-> REASONER[OpenAI-compatible LLM]
    REPORTS[Saved benchmark reports] --> ANALYZER[Explicit-constraint report analyzer]
```

The OpenAI-compatible adapter is tested against a mock HTTP server and has been exercised against local MLX-LM model weights. The simulator remains the default. Prometheus output is a small standard-library text exporter. Optional Compose services provide a Prometheus scrape and provisioned Grafana dashboard; their containers have not yet been run on this host.

For the first local model experiment, MLX-LM's compatible server is the optional serving process and the existing adapter remains the YieldOps integration boundary. The workload CLI takes an explicit served model ID and generation limit, then summarizes client HTTP measurements separately from backend TTFT, TPOT, end-to-end latency, and output throughput. Its synthetic prompts are not a representative production workload.

### Request path

1. `InferenceRequest` validates prompt length, model label, task category, token limit, temperature, and top-p.
2. FastAPI runs the synchronous backend through `asyncio.to_thread`, so a blocking model-server call does not block the event loop.
3. The simulator emits deterministic output and simulated timings/counts. The optional streaming backend posts to an OpenAI-compatible `/chat/completions` endpoint, measures first content and end-to-end wall time, and reads tokenizer usage only when the server returns it. The tested MLX-LM pairing returned usage counts during live requests; 30/30 baseline samples included measured input/output token counts.
4. The API retains metadata only. Prompt and completion content are not part of telemetry or exception records.
5. In-memory summary, profile, anomaly, and cost functions operate on the most recent bounded telemetry sample. `/metrics` exposes per-process request counters and latency histogram buckets.

## Telemetry contract

`InferenceTelemetry.provenance` labels timing values as `simulated`, `measured`, or `estimated`. `token_count_provenance` independently describes token counts because a real server may measure its timing but omit tokenizer usage. In that case token counts are `null`, not whitespace estimates. Summary totals sum known token counts and report how many records lacked counts.

`TelemetrySummary.provenance` is one value when all retained records share provenance and `null` when the sample is mixed or empty. Explicit counts for simulated, measured, and estimated records remain available.

## Cost and intelligence

- `profile_telemetry` groups retained metadata by model and workload category and reports request volume, success/failure counts, token totals, latency percentiles, throughput when the retained time span is non-zero, and peak/per-minute request buckets.
- `estimate_token_cost` applies the submitted per-model USD/1,000-token rates. Its output is always labeled estimated. No provider bill or GPU-hour cost is represented.
- `detect_high_latency` uses a rolling prior-window median and median absolute deviation (MAD); it is a baseline, not an ML detector.
- Forecasting functions compare a last-value forecast with a 24-hour seasonal-naive forecast on a separate generated, time-ordered synthetic dataset.

## Quality evaluation

The historical synthetic quality runner uses labeled JSONL. The v0.3 BANKING77 study adds a pinned public dataset, a train-only classical classifier, a development-only isotonic confidence calibrator, and matched local and cloud LLM measurements. Calibration fits on the 1,892 development rows outside the 77 used for threshold selection. It maps the classifier's top-label confidence to an estimated probability that the label is correct. The classifier chooses the label before calibration. The study uses the existing model adapters and records a durable cloud request ledger.

Offline routing replay reads the calibrated confidence. At the selected threshold of 0.0, both raw and calibrated confidence pass the confidence check for every valid classical prediction. All classical predictions were valid on both scored splits, so calibration had no effect on the final predictions and replay made zero cloud fallbacks. See [calibration evidence and limits](BENCHMARKS.md#confidence-calibration-and-routing).

## Storage and boundaries

The default development application keeps a bounded 10,000-record in-memory store. Set `YIELDOPS_TELEMETRY_DB_PATH` to use the standard-library SQLite store; local Compose mounts it on a named volume. SQLite WAL supports same-host readers with serialized writes and is not suitable for network filesystems or distributed multi-host deployments. Managed storage is still needed for multi-host scale, external backups, and failover.

The optional five-role graph consumes retained prompt-free telemetry and caller-supplied infrastructure observations and benchmark evidence. Deterministic tools calculate and verify the recommendation; an optional LLM can only produce untrusted prose summaries. The approval node pauses and resumes through an in-memory checkpointer by default or a configured SQLite checkpointer. SQLite mode stores a token digest, expiry, decision state, and result so the exact same approval retry is idempotent; changed decisions are rejected. A per-thread POSIX file lock serializes the full checkpoint read/resume/save sequence across local processes using the same database. Approval records intent for future execution; there is no change execution tool. Optional PostgreSQL checkpoints and session locks support shared approval state. Multi-host failover remains unverified. The assessment and approval endpoints are `POST /v1/agents/optimization/assess` and `POST /v1/agents/optimization/{thread_id}/approval`.

Optional PostgreSQL storage supports shared telemetry, checkpoints and rate limits. Static bearer principals and optional OTLP tracing are available. External identity, tenant isolation, continuous GPU collection, cloud billing integration and verified Docker deployment remain open. Native vLLM and DCGM metrics can be read from configured endpoints. The native vLLM parser and signal mapping were checked against a real single-T4 server. Live Prometheus and Grafana integration were outside that campaign. [Validation results](VLLM_T4_RESULTS.md)

## Source map

- API and routes: `src/yieldops/api/main.py`
- Contracts: `src/yieldops/common/schemas.py`
- Backend protocol: `src/yieldops/inference/backend.py`
- Simulator: `src/yieldops/inference/simulator.py`
- Optional streaming adapter: `src/yieldops/inference/openai_compatible.py`
- Telemetry store and exporter: `src/yieldops/telemetry/`
- Optional durable telemetry store: `SQLiteTelemetryStore` in `src/yieldops/telemetry/store.py`
- Workload runner and profiling: `src/yieldops/workload/`
- Cost estimate: `src/yieldops/cost/attribution.py`
- Anomaly baseline: `src/yieldops/evaluation/anomaly.py`
- Forecast baselines: `src/yieldops/forecasting/baselines.py`
- Tests: `tests/unit/`, `tests/integration/`
- Optional direct-peer request limiter: `src/yieldops/api/rate_limit.py`
- Saved-report optimizer: `src/yieldops/optimizer/concurrency.py` and `scripts/analyze_concurrency_sweep.py`
- SQLite backup/restore helpers: `src/yieldops/storage/` and the explicit maintenance CLIs in `scripts/`
- Reproducible experiments: `scripts/run_inprocess_benchmark.py`, `scripts/run_milestone_experiments.py`
- Agent contracts, deterministic tools, graph, and API service: `src/yieldops/agents/`


## Native cloud inference

The optional Anthropic backend implements the existing inference contract using the Claude Messages API. It supports JSON and server sent events, reports provider usage, and estimates cost from a reviewed price table. The streaming API forwards text and emits final telemetry or a sanitized error. The regular API returns a complete JSON response.

Telemetry records carry provider and optional experiment identifiers. SQLite and PostgreSQL persist the same JSON contract, including estimated cost and its pricing source. Prometheus counters distinguish token provenance and label cost as estimated. Experiment identifiers can be used to filter summary and profile responses.

The spending guard reserves an upper estimate before each attempt within one process. It retains reservations when the outcome is unknown. It resets on restart and is not shared across workers. Provider limits are needed for an account wide cap.

Live Haiku 4.5 smoke tests verified streaming and nonstreaming schema responses, measured usage, SQLite persistence and Prometheus counter values. Nonstreaming requests do not expose time to first token.

## v0.3 evaluation path

```mermaid
flowchart LR
  D[Pinned BANKING77] --> T[Training and development split]
  T -->|8,030 training rows| C[TF-IDF logistic regression]
  T -->|1,892 other development rows| K[Fit isotonic calibrator]
  C --> K
  T -->|77 scored development rows| S[Select threshold on development pairs]
  K -->|Calibrated confidence| S
  S --> F[Frozen routing threshold]
  D --> H[Held-out sample]
  H --> M[Matched model outcomes]
  F --> R[Offline routing replay]
  K -->|Calibrated confidence| R
  M --> R
  R --> G[Quality and cost gates]
```

The held-out sample is used for final scoring after the development policy is frozen. Cloud requests pass through the native Anthropic adapter and persistent reservation ledger. The replay combines observed local and cloud timings for fallback. It does not measure a deployed router. Local hardware and energy costs are unmeasured.
