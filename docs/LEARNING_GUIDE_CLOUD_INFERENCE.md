# Cloud inference learning guide

## Request path

The API selects a backend at startup. The native Anthropic adapter sends a Messages API request over HTTPS. It reads either JSON or server sent events, then records prompt free telemetry in the existing store. The explicit streaming route sends text events followed by a completion or error event. The regular route returns a JSON response even when the upstream transport streams.

```mermaid
flowchart LR
  C[Client] --> A[FastAPI]
  A --> B[Anthropic adapter]
  B --> L[Claude Messages API]
  B --> T[Telemetry]
  T --> S[Memory / SQLite / PostgreSQL]
  T --> P[Prometheus]
```

## Understand the measurements

Time to first token (TTFT) measures elapsed time until the first text delta arrives. It is available for streaming requests. End to end latency includes the whole request. TPOT estimates the average time per output token after the first using the provider token count and elapsed time. It includes transport overhead and is not a server token timing measurement. Nonstreaming responses have no TTFT or TPOT.

Token counts come from provider usage. Cost is an estimate using the configured model's standard first party prices, not a provider invoice. The adapter rejects cached usage and unsupported stop reasons. A maximum token stop is reported as truncated. An interrupted stream is a failure even if text has already arrived.

## Local configuration

Select `YIELDOPS_INFERENCE_BACKEND=anthropic`, set `ANTHROPIC_API_KEY` securely, and set `YIELDOPS_ANTHROPIC_MODEL` to a priced model. Set `YIELDOPS_ANTHROPIC_SPEND_CAP_USD` to the approved process budget. Supported models are `claude-haiku-4-5-20251001` and `claude-sonnet-4-6`. Model selection is fixed at startup. Supply that model in requests or omit the model field.

The budget reserves a conservative estimate before each attempt and reconciles known usage. Unknown outcomes retain their reservation. This is a process memory guard and resets on restart. Multiple workers do not share a cap. Provider billing and account limits remain the final authority. Use a provider side limit for a hard account budget.

Timeouts and retries are configurable. Only rate limits are retried, up to the configured bound. Authentication, malformed data, interrupted streams and timeouts do not trigger a retry or simulator fallback.

## Try the API

Use `POST /v1/inference` for JSON and `POST /v1/inference/stream` for text events. Include an optional `experiment_id` such as `incidentiq-triage`. Filter `GET /v1/telemetry/summary?experiment_id=incidentiq-triage` or the workload profile by that identifier. It is a caller label, not an authenticated identity.

## Live benchmark

After explicit approval of the model and cap, set the key in your environment and run

```bash
uv run --locked python -m scripts.benchmark_anthropic --approve-paid-calls --model claude-haiku-4-5-20251001 --cap-usd 0.05
```

The command makes at most two requests, one JSON and one streaming, with retries disabled. It prints metadata and estimates only. Review the provider usage dashboard for billing. No live cloud result is available until this command is authorized and executed.

## Pricing sources

Standard text rates were checked on 2026-12-20 against the [Haiku model page](https://platform.claude.com/docs/en/models/haiku-4-5/overview) and [Sonnet model page](https://platform.claude.com/docs/en/models/sonnet-4-6/overview). Rates exclude caching, tools, discounts and other charges. Review prices before paid use. See the [streaming protocol](https://platform.claude.com/docs/en/build-with-claude/streaming).

## What to learn

Trace a request from the schema through the adapter and store. Compare measured tokens with estimated cost, and explain why a partial stream cannot be treated as a successful completion. Review the offline tests before attempting a paid run.

## Proposed paid run

The proposed model is `claude-haiku-4-5-20251001` with a maximum process budget of USD 0.05. The benchmark makes up to two requests with at most 32 output tokens each and no retries. Actual cost depends on provider token counts. Confirm the model and cap before running. This estimate excludes other account activity.

## Structured validation investigation

The first live request used prompt instructions alone. Its output was not retained, so the exact mismatch is unknown. The saved stop reason was end_turn. The benchmark now sends a Pydantic schema through Anthropic's output_config.format and validates the text with a strict model. Diagnostic categories distinguish malformed JSON, schema mismatches and truncation without including response values.

The remaining approved attempt can be proposed as a streaming structured request. The resume command requires the existing ledger and permits only one further request with retries disabled. Optional synthetic capture writes a private local file under .cloud-smoke/synthetic-debug. It is disabled by default. Review the investigation report before authorizing a live call.

## Live smoke result

The streaming schema request passed. It reported 189 input tokens, 8 output tokens, 935.38 ms TTFT and 1021.37 ms total latency. Estimated cost was $0.000229. The first request and streaming request together cost an estimated $0.000345. The ledger is exhausted at two attempts. See the [release review](V0_2_RELEASE_REVIEW.md) for limits and evidence.

The separately approved nonstreaming schema smoke also passed, with 189 input and 8 output tokens, 879.93 ms latency and $0.000229 estimated cost. All three requests total $0.000574. Both authorizations are exhausted.
