# Models and Machine Learning

## Implemented and selected

`SimulatedInferenceBackend` remains the default and is deterministic Python logic, not an ML model. A separate optional MLX-LM server and the small Qwen checkpoint were downloaded locally and used for verified inference; weights are excluded from version control and the learning package.

A backend boundary and an optional OpenAI-compatible streaming adapter are implemented. Adapter unit tests use `httpx.MockTransport`; they prove payload parsing and telemetry behavior, not model quality or execution. Model name, max output tokens, temperature, and top-p are passed to a compatible serving endpoint. Actual server token counts are used only when returned; there is no whitespace fallback for real inference.

## Hardware fit and inference research (2026-11-17)

The inspected host is an Apple M4 MacBook Air with 16 GB unified memory, macOS 15.6.1, and native ARM64 Python 3.12.16. `nvidia-smi` and Docker are unavailable; therefore NVIDIA/CUDA benchmarking is not possible here.

The official [MLX installation guide](https://github.com/ml-explore/mlx/blob/main/docs/src/install.rst) lists native Apple silicon, Python 3.11+, and macOS 15+ for current MLX wheels, which matches this host. The official [MLX-LM project](https://github.com/ml-explore/mlx-lm) provides generation and an OpenAI-compatible server on Apple Silicon and notes that large models relative to RAM can be slow. Official [vLLM installation guidance](https://docs.vllm.ai/en/latest/getting_started/installation/cpu/) describes macOS Apple Silicon CPU support as experimental and source-build based; the separate [vLLM-Metal documentation](https://docs.vllm.ai/projects/vllm-metal/en/latest/) describes its MLX-backed Apple GPU plugin.

So real small-model inference is supported on this Mac through MLX/MLX-LM. The local experiment is Apple Metal evidence only, not NVIDIA/CUDA performance. The optional runtime and small checkpoint were subsequently installed after approval; the OpenAI-compatible adapter is the integration boundary and the simulator remains the default.

## Local model experiment proposal

Use the existing `OpenAICompatibleBackend` with MLX-LM's OpenAI-compatible server. The official MLX installation guide lists native Apple silicon, Python 3.11+, and macOS 15+ as requirements, which match the recorded host. The model card for [`mlx-community/Qwen2.5-0.5B-Instruct-4bit`](https://huggingface.co/mlx-community/Qwen2.5-0.5B-Instruct-4bit) reports Apache-2.0 licensing and 278 MB of MLX weights. It is a small smoke-test model, not a production recommendation or model-quality benchmark.

The optional `mlx-lm` runtime and 278 MB checkpoint were installed/downloaded locally after authorization; no paid service was used. The environment uses a workspace-local ignored cache. Reproduce with:

```bash
HF_HOME="$PWD/.cache/huggingface" mlx_lm.server \
  --model mlx-community/Qwen2.5-0.5B-Instruct-4bit \
  --host 127.0.0.1 --port 8080
```

Verified latency run: one warmup followed by 30 measured classification requests, 30/30 successful. All timing and token usage samples were measured. A separate 24-example synthetic quality smoke test scored 4/24 correct (accuracy 0.167, macro-F1 0.122), with two invalid labels. That low score means this checkpoint is a latency/integration smoke-test model, not a suitable classification candidate. The small hand-authored dataset is not representative user data. See `docs/EXPERIMENTS.md` for both results. This is Apple Metal evidence only; no CUDA or production-capacity claim follows.

## Forecast and anomaly methods

The project now has two deterministic forecast baselines: last value and 24-hour seasonal naive. A time-aware holdout evaluates these on generated data. The anomaly baseline uses a rolling prior-window median/MAD rule. Neither is trained ML; no real workload series has been collected. Current results should be described as synthetic baseline exercises only.

## Not implemented

No agents or orchestration, actual forecast training, representative model-quality evaluation set, separate tokenizer library, GPU telemetry, optimization, or evidence-backed savings claim exists. A small synthetic quality smoke test is implemented but does not validate real-world usefulness.
