# Measured vLLM capture

`metrics-sanitized.prom` is the allowlisted final scrape from the v0.6.0
smoke test of vLLM 0.11.2 on one NVIDIA T4. It preserves the numerical
gauge, token-counter and histogram samples exported by the smoke script.
The only labels are a generic served-model alias and engine index. The
source is the single-T4 campaign documented in the
[results report](../../../docs/VLLM_T4_RESULTS.md).
