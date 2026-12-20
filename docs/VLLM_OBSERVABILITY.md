# vLLM observability

vLLM exposes Prometheus metrics on its serving endpoint. The supported gauge
reader preserves the complete series labels and reports running requests,
waiting requests and KV-cache usage when present. The cache value is a
fraction from zero to one. Missing metrics remain absent.

## Inspect a server

With an authorized vLLM server running, use
`uv run python -m scripts.read_vllm_metrics --url http://127.0.0.1:8000/metrics`.
This performs a read-only HTTP request. Select the exact label set when
converting a series through `vllm_infrastructure_signals`. The conversion
changes the cache fraction to a percentage for agent diagnostics.

The example `monitoring/prometheus.vllm.example.yml` scrapes a target named
`vllm:8000`. Replace it with the authorized server address. The optional
`dashboards/yieldops-vllm.json` dashboard includes queue, cache and p95
TTFT/TPOT panels. Import it into Grafana with a Prometheus datasource whose
UID is `prometheus`. Confirm the metric names and labels against the actual
server version before relying on the panels.

The parser and mapping are fixture-tested. No live vLLM server or NVIDIA GPU
was available for this verification. A parsed payload cannot independently
prove its source is genuine. Mark fixture data as simulated when mapping it.

See the [vLLM production metrics reference](https://docs.vllm.ai/en/stable/usage/metrics/).
