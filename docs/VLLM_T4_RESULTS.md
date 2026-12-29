# Single-T4 vLLM results

YieldOps checked its native metric mapping against a real vLLM server, measured throughput and client latency across 12 conditions, and evaluated two alerting rules on injected faults. The server used one NVIDIA Tesla T4, vLLM 0.11.2, Torch 2.9.0 cu128, and Qwen2.5-1.5B-Instruct at revision `989aa7980e4cf806f80c7fef2b1adb7bc71aa306` in float16. The load generator and loopback-only server shared the Debian 12 VM. [Frozen design and commands](VLLM_T4_CAMPAIGN.md) · [Aggregate data](../experiments/vllm_t4/aggregates.json)

Two setup amendments were made after the protocol was frozen and before any benchmark data was collected. Debian pip 23.0.1 failed on the `uvicorn[standard]` dependency in hash-checking mode. Installation resumed with `--no-deps`, using all entries in the hash-checked lock, and `pip check` verified dependencies. Two initial smoke startup attempts failed when FlashInfer tried to JIT-compile without the CUDA compiler. The operator set `VLLM_ATTENTION_BACKEND=TRITON_ATTN` before the successful smoke. Both scheduler settings used Triton throughout the measured campaign. No comparison with FlashInfer was performed.

## Telemetry agreement

After one warm-up, five isolated streamed requests completed. Each reported 70 input and 32 output tokens. The server counter increased by 160 output tokens, matching the client. The three mapped gauges agreed with a separate read of native metric values. Running and waiting reached zero. Each timing histogram advanced by five observations.

| Mean timing | vLLM histogram delta (ms) | Client (ms) | Absolute difference (ms) | Allowance (ms) |
| --- | ---: | ---: | ---: | ---: |
| Time to first token (TTFT) | 25.903 | 31.435 | 5.531 | 100.000 |
| Time per output token (TPOT) | 24.813 | 24.823 | 0.011 | 10.000 |
| End to end (E2E) | 795.078 | 801.397 | 6.319 | 200.349 |

The client measures delivered text frames and stream completion. Its TPOT can differ when text chunks group or omit token boundaries. The archived final scrape includes warm-up. The earlier scrape was not retained separately, so this review recomputed client means, tolerances and timing differences using the saved server deltas. The final counter and histogram counts were verified against the retained scrape. [Measured parser fixture](../tests/fixtures/vllm/README.md)

## GPU benchmark

Each condition comprises three 60-second windows after warm-up. Short and long prompts contained 70 and 1,030 input tokens, respectively. Each valid response generated 32 tokens. All 36 windows completed. All 10,059 attempted requests succeeded, including 318 drain completions. Throughput counts only the 9,741 completions inside their windows. Latency includes drain completions. Each condition had at least 100 valid completions and qualifies for a p95. The aggregate data includes 1,080 GPU samples summarized by utilization, memory used, power draw and temperature.

| Prompt | Scheduler | Concurrency | Valid | Requests/s | Tokens/s | TTFT median / p95 (ms) | TPOT median / p95 (ms) | E2E median / p95 (ms) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Short | Default | 1 | 232 | 1.27 | 40.7 | 30.0 / 31.4 | 24.2 / 24.8 | 781.9 / 799.1 |
| Short | Default | 4 | 872 | 4.78 | 152.9 | 59.6 / 63.0 | 24.8 / 25.7 | 828.5 / 856.7 |
| Short | Default | 8 | 1649 | 9.03 | 288.9 | 85.8 / 93.5 | 25.6 / 26.8 | 877.3 / 907.0 |
| Short | Default | 16 | 3040 | 16.62 | 531.9 | 99.4 / 174.0 | 27.3 / 29.3 | 954.0 / 1011.4 |
| Short | Cap 4 | 8 | 912 | 4.93 | 157.9 | 832.6 / 863.1 | 24.8 / 25.7 | 1601.6 / 1663.9 |
| Short | Cap 4 | 16 | 940 | 4.96 | 158.6 | 2433.3 / 2473.8 | 24.8 / 25.4 | 3202.2 / 3248.5 |
| Long | Default | 1 | 172 | 0.94 | 30.0 | 296.4 / 300.9 | 24.4 / 25.1 | 1053.5 / 1075.0 |
| Long | Default | 4 | 384 | 2.07 | 66.1 | 583.0 / 592.5 | 42.2 / 51.0 | 1888.4 / 1916.3 |
| Long | Default | 8 | 486 | 2.57 | 82.1 | 585.6 / 1422.8 | 77.3 / 86.1 | 2984.9 / 3309.1 |
| Long | Default | 16 | 546 | 2.77 | 88.5 | 1127.2 / 2597.1 | 135.6 / 161.0 | 5337.0 / 6546.4 |
| Long | Cap 4 | 8 | 400 | 2.09 | 66.8 | 2152.9 / 2203.0 | 50.6 / 51.6 | 3726.3 / 3799.8 |
| Long | Cap 4 | 16 | 426 | 2.10 | 67.2 | 5872.2 / 6066.9 | 50.6 / 51.3 | 7439.3 / 7649.1 |

The rule requires p95 E2E at or below five seconds. When both settings qualify, the winner must exceed the other setting's output throughput by more than 10%.

| Matched condition | Default p95 E2E | Cap 4 p95 E2E | Result |
| --- | ---: | ---: | --- |
| Short, concurrency 8 | 0.907 s | 1.664 s | Default |
| Short, concurrency 16 | 1.011 s | 3.249 s | Default |
| Long, concurrency 8 | 3.309 s | 3.800 s | Default |
| Long, concurrency 16 | 6.546 s | 7.649 s | No clear winner. Both exceeded the latency limit. |

![Output throughput by prompt length, scheduler and concurrency](../experiments/vllm_t4/throughput.png)

![P95 end-to-end latency with the five-second benchmark limit](../experiments/vllm_t4/latency.png)

## Detection

The rolling median absolute deviation (MAD) rule used 20 preceding successful responses and its unchanged 3.5 score cutoff. The fixed rule alerted on any request error or E2E latency at or above **1,563.838 ms**, twice the GPU sweep's short-prompt concurrency-1 median of **781.919 ms**. The threshold was recorded before detection and remained fixed. The fixed rule's latency threshold is separate from the five-second GPU benchmark limit.

| Scenario | Rolling MAD alarms / runs (95% Wilson) | Fixed rule alarms / runs (95% Wilson) | Median first alarm, with observed range |
| --- | --- | --- | --- |
| Normal control | 6/15 (19.8–64.3%) | 0/15 (0.0–20.4%) | MAD 8.686 s (0.833–20.128 s) |
| Traffic spike | 5/5 (56.6–100%) | 0/5 (0.0–43.4%) | MAD 0.971 s (0.952–1.026 s) |
| Long-prompt shift | 5/5 (56.6–100%) | 0/5 (0.0–43.4%) | MAD 1.042 s (1.029–1.082 s) |
| Server stop | 0/5 (0.0–43.4%) | 5/5 (56.6–100%) | Fixed 0.868 s (0.867–0.868 s) |

In normal controls, MAD produced false alarms in **6/15 runs (40.0%)** and on **10/390 requests (2.56%)**. The fixed rule produced **0/15** and **0/390**. Request denominators include every post-transition attempt in normal runs. The server-stop trials recorded 400 connection errors and no successful responses. MAD needs successful responses to score latency. Delays are conditional on detection. Five detections per fault are too few for the prespecified delay interval. The normal-control MAD delay range is also the conditional median interval under the protocol's independence assumption. Samples are small and share one VM. Requests within a run are dependent, so there is no request-level confidence interval.

![Run-level alarm proportions with 95 percent Wilson intervals](../experiments/vllm_t4/detection.png)

Pooled median E2E rose from 776 to 959 ms for the spike (about **23%**, measured at 23.7%) and from 782 to 1,049 ms for the prompt shift (**34%**). The changes show sensitivity to deliberately induced latency shifts. They do not establish user harm. The idea of combining the two alerts arose after reviewing these results and is untested.

## Evidence and limits

The offline reconstruction used the 36 raw benchmark windows and all 30 detection trials. It reproduced every saved benchmark and detection summary field and each trial's alert counts and first-alarm delays. It kept every planned condition and the original thresholds. Only aggregates and an allowlisted metrics fixture are included here.

The findings apply to one T4, one 1.5B model, the Triton attention backend, synthetic prompts, fixed 32-token outputs, and a client and server on the same VM. The operator injected each tested problem. Prometheus and Grafana were not run against the live server. The readout verifies YieldOps' handling of native vLLM samples and offers descriptive comparisons within this workload. Production throughput, remote-client latency, real-incident detection, and alert delivery remain unverified.
