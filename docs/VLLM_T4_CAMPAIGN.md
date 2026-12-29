# YieldOps single-T4 vLLM campaign protocol

The campaign is complete. This protocol preserves the prespecified measurement and decision rules. Two setup amendments were made after freeze and before measurement. [Measured results](VLLM_T4_RESULTS.md)

## Audit

| Existing component | Evidence and vLLM 0.11.2 risk |
| --- | --- |
| `telemetry/vllm.py` and `agents/vllm_signals.py` | Synthetic unit fixtures and the measured smoke capture cover the three gauges and exact series labels. The parser ignores counters and histograms. Running and waiting are counts; KV cache is a fraction, converted to percent by the signal mapper. Real `model_name` and `engine` labels must identify one complete series. Missing gauges, additional engines, label changes, duplicates or invalid values stop smoke. Feed fixtures explicit simulated provenance. |
| `dashboards/yieldops-vllm.json` and `monitoring/tests/vllm-rules.test.yml` | Dashboard expressions were tested against synthetic series. The dashboard requires `job="vllm"`, real scrapes and sufficient samples. Its rolling histogram p95 is a monitoring view and is excluded from scored benchmark results. vLLM 0.11.2 exposes request-level TPOT and inter-token latency as distinct histograms. The campaign uses request-level TPOT. |
| `monitoring/yieldops-alerts.yml` | Existing alerts query YieldOps API metrics or target health. Scraping native vLLM alone cannot populate the API metric alerts. The detection test compares request-level rules and keeps its results separate from Prometheus alert delivery. Existing alert rules stay unchanged. |
| `evaluation/anomaly.py` | The existing rolling median/MAD detector was evaluated using generated traffic and injected faults on the real server. Its preceding-window baseline can adapt to a sustained change. Zero MAD can flag any latency increase. It receives successful request latency and cannot independently detect a stopped server without responses. |
| Concurrency and workload tools | The fixed-count sweep targets YieldOps `/v1/inference` and embeds API-specific telemetry. Its Apple Silicon runs are separate from this protocol and the earlier concurrency jump remains unexplained. This campaign uses native streaming completions with a fixed wall window and reuses the existing nearest-rank percentile helper. |

Sources: [vLLM 0.11.2 metrics](https://docs.vllm.ai/en/v0.11.2/design/metrics/) · [Pinned metric implementation](https://docs.vllm.ai/en/v0.11.2/api/vllm/v1/metrics/loggers/) · [vLLM serve options](https://docs.vllm.ai/en/v0.11.2/cli/serve/)

## Fixed setup and smoke (15 minutes)

- Debian 12 x86_64, Python 3.11 for the vLLM environment, one Tesla T4 (SM 7.5), driver 550.54.15. The package's supported Python range is unchanged. VM scripts import selected Python 3.11-compatible source modules rather than install the YieldOps package there. On the Mac use the existing YieldOps Python 3.12 environment.
- SHA-256-pinned vLLM 0.11.2 x86_64 release wheel built for CUDA 12.8, Torch 2.9.0 cu128. Setup installs from the [hashed Linux x86_64 Python 3.11 lock](../scripts/vllm_campaign/requirements-linux-x86_64-py311.txt), compiled with a strict December 1, 2025 UTC cutoff. The three official PyTorch CUDA wheels use SHA-256-pinned URLs whose primary host reports October 2025 dates. Each install verifies hashes. The environment freeze records what was installed. Pin Qwen2.5-1.5B-Instruct at revision `989aa7980e4cf806f80c7fef2b1adb7bc71aa306` (Apache 2.0). FP16, one GPU, max model length 2,048, GPU memory fraction 0.80, eager execution, zero CPU swap, prefix caching off, request logging disabled. Only the alternative sets `max_num_seqs=4`. The baseline keeps the server's scheduler default within these common settings. Record the resolved versions and server logs.
- Driver 550 is within the CUDA 12.x minor-version compatibility range. PTX/JIT or newer driver calls can still fail. Allow up to 180 seconds for the CUDA probe and 90 seconds for pip check, both bounded by the setup deadline. Require a CUDA FP16 operation, one model startup and streamed output on the exact setup. After freeze, the operator chose `TRITON_ATTN` when FlashInfer required an unavailable CUDA compiler. There were no driver, system package, or model changes. The measured setup also used `--no-deps` alongside `--require-hashes` to work around pip 23.0.1 rejecting `uvicorn[standard]` in hash mode. Both amendments preceded benchmark data collection.
- Loopback port 8000 on the VM. Warm up one request, scrape before and after five isolated serial short requests. Require one complete model series and idle running/waiting values of zero before and after. After the final client response, poll both gauges for up to five seconds before taking the final snapshot. A gauge that never settles fails smoke. Compare all three mapped gauges to an independent parse of the exact same exposition within `1e-9` in their displayed units. Generation token delta must equal the client's reported total, and each of the three histogram counts must increase by exactly five.
- Compare server mean timing from histogram deltas and client mean timing for TTFT, TPOT and E2E. Allowed absolute differences are max(100 ms, 25% of client mean) for TTFT and E2E, max(10 ms, 25%) for TPOT. Preserve the two measurement boundaries even when agreement passes. The expectation is only for this serial comparison.
- Save the allowlisted numeric metric lines and safe model/engine labels in `metrics-sanitized.prom` after successful real smoke. The reviewed final scrape is now the [measured regression fixture](../tests/fixtures/vllm/README.md). The smoke process holds the server for two minutes after validation for the Mac tunnel check.

Sources: [vLLM T4 and Python requirements](https://docs.vllm.ai/en/v0.11.2/getting_started/installation/gpu/) · [vLLM release assets](https://github.com/vllm-project/vllm/releases/tag/v0.11.2) · [CUDA 12.8 release build](https://github.com/vllm-project/vllm/blob/v0.11.2/.buildkite/release-pipeline.yaml) · [NVIDIA driver compatibility](https://docs.nvidia.com/deploy/cuda-compatibility/latest/minor-version-compatibility.html) · [Pinned model](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct/tree/989aa7980e4cf806f80c7fef2b1adb7bc71aa306)

## GPU benchmark (75-minute phase limit)

- Fixed prompt prefix `Continue the synthetic list: ` with 64 or 1,024 repetitions of ` blue`. Log the actual provider prompt-token counts. Exactly 32 generated tokens required per valid response, temperature 0, seed 6050, no EOS stopping. Require terminal SSE marker and provider usage. Every HTTP, transport, timeout or invalid-output failure stays in the record. Per-attempt total timeout 10 seconds; wait 250 ms after an error to avoid a tight loop.
- Two prompts crossed with baseline concurrency 1, 4, 8 and 16 and cap-four concurrency 8 and 16. Three repeats per cell give 36 scored windows. Six server-start blocks (one per configuration and repeat), seed 6050 shuffles blocks and their order within each block. Each server start has up to 300 seconds and one retry if time allows. Every failed attempt produces a separate record. Startup failures leave unmeasured windows pending for resume. Reserve 315 seconds for an individual start and 95 seconds for a run. Each run has 10 seconds of warm-up plus its drain, then 60 seconds of closed-loop request admission and up to 10 seconds of drain. A new request replaces each completed request until the admission window ends.
- TTFT is time to first nonempty text frame, TPOT is time from first to last such frame divided by 31, and E2E is time through the terminal SSE marker. Report requests/s and output tokens/s using completions inside the 60-second window. Latency distributions include valid drain completions. This TPOT is a delivery proxy when chunks group or suppress tokens.
- Sample native gauges plus nvidia-smi utilization, MiB used, watts, and temperature every 2 seconds on a best-effort basis. Missing GPU or scrape samples are visible. Report median and count per metric and condition, with nearest-rank p95 only at 100 or more valid completions. Runs with no valid warm-up are recorded as failed.
- Hard score limit is pooled client p95 E2E ≤ 5,000 ms. Compare only matched prompt and client concurrency 8 or 16. Require all three runs per configuration, GPU evidence, no request errors and a reportable p95 for both. If only one passes the latency limit, it wins that cell. If both pass, require over 10% higher output throughput. Otherwise report “no clear winner.” These are descriptive decisions. Each cell keeps independent results.

## Detection (45-minute phase limit)

Enter only after the GPU summary is complete and **60 minutes remain** before scheduled shutdown. Keep the anomaly rule fixed. Before any detection trial, write `detection-threshold.json` with the fixed threshold of twice the pooled client median E2E latency from all three baseline short-prompt concurrency-1 windows. Detection requires a finished GPU sweep. Resume reuses the saved threshold. Use seed 6051 to randomize five repeats each of spike, long-prompt shift and server stop, plus 15 normal controls. Each begins with 20 successful serial short baseline requests within 40 seconds. The response observation window offers load for 20 seconds and includes the bounded drain. Normal remains short at concurrency 1, spike jumps to concurrency 16 with short prompts, long changes to the long prompt at concurrency 1, and stop terminates only the campaign's own vLLM process group before probing. Restart that group for the next run if needed.

Replay the two rules in completion order with no future observations in the baseline. The existing robust detector uses trailing window 20 and score ≥3.5 on successful latency. The fixed comparator alerts on a request error or E2E at or above the frozen threshold. A positive run is any post-injection alarm. For controls, report both runs with any alarm divided by observed runs and flagged requests divided by all observed post-transition requests, including errors. No request-level confidence interval is reported because requests within a run are dependent. Record failed setup trials separately and compute 95% Wilson intervals on observed run-level counts with planned denominators shown alongside. Delay is first alarm minus the recorded transition time, including process-stop overhead. Report raw detected delays, median and observed range. An extremes-based interval for the conditional median is shown only at six or more detected runs, which is unavailable for five-repetition fault groups. Intervals assume independent runs and describe this setup. The 30 runs may be correlated because they share a host.

## Operator schedule

Time starts when the VM is started. Target shutdown by minute 120. Minutes refer to the VM clock; unfinished phases can be stopped with individual run files intact.

| Minutes | Action |
| --- | --- |
| 0–5 | Verify the data mount, VM start timestamp and authority to shut down the machine without interrupting the other project. Schedule the deadline from both owner start and kernel uptime. Confirm cloud-console stop access. |
| 5–40 | Isolated install, CUDA probe and one pinned model download. Resume failed setup with the same command and epoch in the same boot. Completed steps are skipped and the minute-40 setup deadline stays fixed. |
| 40–55 | Real smoke, metric comparisons and Mac tunnel check. Stop on failure. |
| 55–130 | GPU campaign, at most 75 minutes. Save each measured or failed request window. Resume skips recorded IDs and retries windows pending after a failed server start. The original phase clock still applies. |
| 120 target, up to 135 | If the GPU campaign finishes early, export and aim to stop by minute 120. If it uses the full phase window, export by minute 135. Start detection only with 60 minutes remaining before scheduled shutdown, which generally requires a GPU finish before minute 118. |
| Up to 45 min after detection starts | Run detection if admitted. Preserve incomplete results if time runs out. |
| By 175 | Finish export and shut down. The scheduled cutoff is no later than minute 180; verify stopped state in the cloud console. |

The shutdown is scheduled conservatively at least one minute before the three-hour ceiling. Use the independent console stop path by minute 175 if the guest timer or SSH becomes unresponsive. The setup checks the filesystem device against the root device and requires an actual mount point and 30,000,000,000 available bytes before initial setup. Resumes account for space already used by this installation. It writes under `/mnt/yieldops`. System shutdown scheduling is the only privileged action. It affects the entire VM and must be approved with confirmation that no other project process needs the VM. The owner keeps an independent console stop path and verifies the stopped state. Attached disks can continue to incur storage charges. [Compute Engine stop behavior](https://cloud.google.com/compute/docs/instances/stop-start-instance)

## Exact commands after approval

Set `VM_SSH` to your existing approved SSH alias and `BUNDLE` to the absolute path of the supplied `yieldops-v0.6-vm-source.tar.gz`. Record the exact VM start time as a 10-digit UTC Unix timestamp. If the VM is already running, use its actual start time. The source transfer fails if the dedicated disk guard fails or the destination already exists. Review and approve shutting down the entire guest before starting the clock.

```sh
# Mac, after authorization and VM start:
export VM_SSH='<approved-ssh-alias>'
export BUNDLE='<absolute-bundle-path>'
ssh "$VM_SSH" 'set -eu
  d=/mnt/yieldops
  test -d "$d" && test ! -L "$d" && test "$(realpath "$d")" = "$d"
  mountpoint -q "$d"
  test "$(stat -c %d "$d")" != "$(stat -c %d /)"
  test "$(df -B1 --output=avail "$d" | tail -1)" -ge 30000000000
  umask 077
  mkdir "$d/source"
  tar -xzf - --no-same-owner -C "$d/source"
' < "$BUNDLE"
ssh "$VM_SSH"
```

```sh
# VM, from the transferred source directory
export VM_STARTED_EPOCH='<10-digit-VM-power-on-epoch>'
cd /mnt/yieldops/source
bash scripts/vllm_campaign/setup.sh --approve-shutdown "$VM_STARTED_EPOCH"
source /mnt/yieldops/v06/environment.sh
cd /mnt/yieldops/source
/mnt/yieldops/v06/env/bin/python -B -m scripts.vllm_campaign.smoke
# Only after the smoke passes:
/mnt/yieldops/v06/env/bin/python -B -m scripts.vllm_campaign.campaign gpu
# Optional, only after the 60-minute admission check:
/mnt/yieldops/v06/env/bin/python -B -m scripts.vllm_campaign.campaign detection
# After exporting evidence:
bash scripts/vllm_campaign/cleanup.sh --shutdown
```

```sh
# Mac, while VM smoke is holding the server. Replace VM_SSH with the approved SSH alias.
ssh -NT -o ExitOnForwardFailure=yes -L 127.0.0.1:18000:127.0.0.1:8000 "$VM_SSH"
# Second Mac terminal at the campaign checkout. Set YIELDOPS_PYTHON to your
# existing YieldOps environment's absolute Python executable.
PYTHONPATH=src:. "$YIELDOPS_PYTHON" -B -m scripts.vllm_campaign.smoke --observe
# Before shutting down, export all results into a freshly created private folder:
umask 077
mkdir yieldops-v06-private-results
scp -r "$VM_SSH:/mnt/yieldops/v06/results/." yieldops-v06-private-results/
```

If setup fails after scheduling shutdown, preserve the error and rerun the same command on the same boot before minute 40. After the setup deadline, or if shutdown scheduling fails, stop from the console. If smoke fails, use cleanup or the console. Each GPU or detection run writes a separate artifact; repeat the same phase command to resume within its original deadline.

Results describe generated load on one older GPU and deliberately injected problems. They cannot establish production load capacity, model quality, general incident detection effectiveness, or cost savings. Reports must preserve failed runs and remain private until reviewed.
