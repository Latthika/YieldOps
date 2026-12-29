"""Execute the frozen single-GPU protocol. All endpoints are IPv4 loopback."""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import fcntl
import json
import math
import os
import random
import re
import signal
import socket
import statistics
import subprocess
import time
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import httpx

from yieldops.agents.vllm_signals import vllm_infrastructure_signals
from yieldops.common.schemas import InferenceTelemetry
from yieldops.evaluation.anomaly import detect_high_latency
from yieldops.telemetry.vllm import parse_vllm_metrics
from yieldops.workload.generator import nearest_rank

ROOT = Path("/mnt/yieldops/v06")
MODEL = "qwen-staging"
PROVENANCE = "live-vllm"
SEED = 6050
PORT = 8000
OUTPUT = 32
TIMEOUT = 10
WALL = 60
WARM = 10
LATENCY_MS = 5000
GPU_PHASE_SECONDS = 75 * 60
SERVER_START_SECONDS = 300
START_RESERVE = SERVER_START_SECONDS + 15
RUN_RESERVE = 95
SHORT = "Continue the synthetic list: " + " blue" * 64
LONG = "Continue the synthetic list: " + " blue" * 1024
COUNTER = "vllm:generation_tokens_total"
HIST = {
    "ttft_ms": "vllm:time_to_first_token_seconds",
    "tpot_ms": "vllm:request_time_per_output_token_seconds",
    "e2e_ms": "vllm:e2e_request_latency_seconds",
}


def require_campaign_environment():
    required = {
        "HOME": ROOT / "home",
        "TMPDIR": ROOT / "tmp",
        "XDG_CACHE_HOME": ROOT / "cache",
        "HF_HOME": ROOT / "cache/hf",
    }
    if any(
        os.environ.get(key) != str(path) or path.resolve() != path
        for key, path in required.items()
    ):
        raise SystemExit(
            "Source the private campaign environment on the separate disk first."
        )


def workspace():
    mount = ROOT.parent
    if (
        ROOT.resolve() != ROOT
        or not os.path.ismount(mount)
        or mount.stat().st_dev == Path("/").stat().st_dev
        or not (ROOT / "setup-complete").is_file()
    ):
        raise SystemExit("Prepared separate YieldOps mount required.")
    if time.time() >= int((ROOT / "deadline").read_text()) - 120:
        raise SystemExit("VM deadline approaching.")
    require_campaign_environment()
    return ROOT


def write_json(path, value):
    # A result becomes visible only after the complete payload is durable.
    temp = path.with_name(path.name + "." + uuid4().hex + ".tmp")
    with temp.open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp, path)
    fd = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def client(port=PORT):
    return httpx.AsyncClient(
        base_url=f"http://127.0.0.1:{port}",
        timeout=TIMEOUT,
        trust_env=False,
        follow_redirects=False,
    )


def stop(proc):
    if proc.poll() is None:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(proc.pid, signal.SIGTERM)
        try:
            proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()


@contextmanager
def server(root, name, block):
    environment = dict(
        os.environ,
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        CUDA_VISIBLE_DEVICES="0",
        VLLM_LOGGING_LEVEL="INFO",
        VLLM_WORKER_MULTIPROC_METHOD="spawn",
        VLLM_CACHE_ROOT=str(root / "cache/vllm"),
        TORCHINDUCTOR_CACHE_DIR=str(root / "cache/torch"),
        TRITON_CACHE_DIR=str(root / "cache/triton"),
        CUDA_CACHE_PATH=str(root / "cache/cuda"),
    )
    args = [
        str(root / "env/bin/python"),
        "-B",
        "-m",
        "vllm.entrypoints.openai.api_server",
        "--model",
        str(root / "model"),
        "--served-model-name",
        MODEL,
        "--host",
        "127.0.0.1",
        "--port",
        str(PORT),
        "--dtype",
        "float16",
        "--max-model-len",
        "2048",
        "--gpu-memory-utilization",
        "0.80",
        "--swap-space",
        "0",
        "--enforce-eager",
        "--no-enable-prefix-caching",
        "--no-enable-log-requests",
    ]
    if block == "cap4":
        args += ["--max-num-seqs", "4"]
    # Reject an existing listener rather than sending traffic to another process.
    with socket.socket() as probe:
        probe.settimeout(1)
        if probe.connect_ex(("127.0.0.1", PORT)) == 0:
            raise RuntimeError("Loopback port already in use")
    with (root / "results" / f"{name}-{uuid4().hex}.server.log").open("x") as log:
        process = subprocess.Popen(
            args,
            env=environment,
            cwd=root,
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            with httpx.Client(timeout=2, trust_env=False) as probe:
                until = time.monotonic() + SERVER_START_SECONDS
                while time.monotonic() < until and process.poll() is None:
                    try:
                        response = probe.get(
                            f"http://127.0.0.1:{PORT}/v1/models",
                            timeout=max(0.001, min(2, until - time.monotonic())),
                        )
                        if response.status_code == 200 and [
                            m["id"] for m in response.json()["data"]
                        ] == [MODEL]:
                            yield process
                            return
                    except httpx.HTTPError:
                        pass
                    time.sleep(max(0, min(2, until - time.monotonic())))
            raise RuntimeError("vLLM startup failed")
        finally:
            stop(process)


class ServerStartFailed(RuntimeError):
    """Both startup attempts failed before any request window ran."""


@contextmanager
def ready_server(root, name, block, check_time):
    with contextlib.ExitStack() as stack:
        for attempt in (1, 2):
            check_time(START_RESERVE + RUN_RESERVE)
            try:
                process = stack.enter_context(server(root, name, block))
            except (
                OSError,
                RuntimeError,
                httpx.HTTPError,
                ValueError,
                KeyError,
            ) as exc:
                write_json(
                    root / "results" / f"{name}-{uuid4().hex}.start-failure.json",
                    {"block": block, "attempt": attempt, "error": type(exc).__name__},
                )
            else:
                yield process
                return
        raise ServerStartFailed(
            f"Startup failed twice for {name}. Windows remain pending."
        )


async def request(http, prompt):
    started = time.monotonic()
    first = last = None
    usage = None
    finished = False
    error = None
    payload = {
        "model": MODEL,
        "prompt": SHORT if prompt == "short" else LONG,
        "max_tokens": OUTPUT,
        "min_tokens": OUTPUT,
        "ignore_eos": True,
        "temperature": 0,
        "seed": SEED,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    try:
        async with (
            asyncio.timeout(TIMEOUT),
            http.stream("POST", "/v1/completions", json=payload) as response,
        ):
            if response.status_code != 200:
                error = f"http_{response.status_code}"
            else:
                async for line in response.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        finished = True
                        break
                    frame = json.loads(data)
                    if frame.get("usage") is not None:
                        usage = frame["usage"]
                    if any(x.get("text") for x in frame["choices"]):
                        last = time.monotonic()
                        if first is None:
                            first = last
                if (
                    not finished
                    or first is None
                    or not usage
                    or usage["completion_tokens"] != OUTPUT
                    or type(usage["prompt_tokens"]) is not int
                    or usage["prompt_tokens"] <= 0
                ):
                    error = "invalid_stream_or_token_count"
    except (httpx.HTTPError, TimeoutError, KeyError, TypeError, ValueError) as exc:
        error = type(exc).__name__
    ended = time.monotonic()
    return {
        "started": started,
        "finished": ended,
        "error": error,
        "ttft_ms": (first - started) * 1000 if first is not None else None,
        "tpot_ms": (last - first) * 1000 / (OUTPUT - 1) if not error else None,
        "e2e_ms": (ended - started) * 1000,
        "output_tokens": usage["completion_tokens"] if not error else None,
        "input_tokens": usage["prompt_tokens"] if not error else None,
    }


async def metrics(http):
    response = await http.get("/metrics")
    response.raise_for_status()
    parsed = parse_vllm_metrics(response.text)
    if len(parsed["series"]) != 1 or parsed["rejected_samples"]:
        raise ValueError("Expected one complete native metric series")
    labels = parsed["series"][0]["labels"]
    if (
        labels.get("model_name") != MODEL
        or set(labels) - {"model_name", "engine"}
        or ("engine" in labels and not re.fullmatch(r"[0-9]+", labels["engine"]))
    ):
        raise ValueError("Unexpected metric labels")
    parsed_gauges = parsed["series"][0]["gauges"]
    if set(parsed_gauges) != {
        "running_requests",
        "waiting_requests",
        "kv_cache_fraction",
    }:
        raise ValueError("Missing supported gauges")
    raw = {}
    capture = []
    expected = {
        COUNTER,
        "vllm:num_requests_running",
        "vllm:num_requests_waiting",
        "vllm:kv_cache_usage_perc",
    } | {v + suffix for v in HIST.values() for suffix in ("_sum", "_count")}
    for line in response.text.splitlines():
        stem, separator, rest = line.partition("{")
        if stem not in expected:
            continue
        # The frozen, single-model metric format has only these safe ASCII labels.
        label_text, close, value = rest.partition("}")
        items = re.findall(r'([a-z_]+)="([a-zA-Z0-9_-]+)"', label_text)
        if (
            not separator
            or not close
            or ",".join(f'{key}="{label}"' for key, label in items) != label_text
            or len(items) != len(labels)
            or dict(items) != labels
            or stem in raw
        ):
            raise ValueError("Unexpected metric series or label")
        value = float(value.strip())
        if not math.isfinite(value) or value < 0:
            raise ValueError("Unexpected metric value")
        raw[stem] = value
        capture.append(f"{stem}{{{label_text}}} {value}")
    if raw.keys() != expected:
        raise ValueError("Missing native counter or histogram samples")
    # Fixtures explicitly supply simulated provenance, irrespective of parser availability.
    signals = vllm_infrastructure_signals(
        parsed,
        labels=labels,
        provenance="measured" if PROVENANCE == "live-vllm" else "simulated",
    ).model_dump()
    for field, stem, factor in (
        ("active_requests", "vllm:num_requests_running", 1),
        ("queue_depth", "vllm:num_requests_waiting", 1),
        ("kv_cache_utilization", "vllm:kv_cache_usage_perc", 100),
    ):
        if abs(signals[field]["value"] - raw[stem] * factor) > 1e-9:
            raise ValueError("Gauge does not match independent raw parser")
    return {"signals": signals, "raw": raw, "capture": "\n".join(capture) + "\n"}


def verify_telemetry(before, after, rows):
    raw1, raw2 = before["raw"], after["raw"]
    checks = {"valid_requests": len(rows) == 5 and all(not x["error"] for x in rows)}
    if not checks["valid_requests"]:
        return {"checks": checks}
    checks["idle_gauges"] = all(
        snapshot["signals"][key]["value"] == 0
        for snapshot in (before, after)
        for key in ("active_requests", "queue_depth")
    )
    checks["generation_tokens"] = raw2[COUNTER] - raw1[COUNTER] == sum(
        x["output_tokens"] for x in rows
    )
    comparisons = {}
    for key, label in HIST.items():
        n = raw2[label + "_count"] - raw1[label + "_count"]
        mean = (
            (raw2[label + "_sum"] - raw1[label + "_sum"]) * 1000 / n if n > 0 else None
        )
        observed = statistics.mean(x[key] for x in rows)
        tolerance = max(10 if key == "tpot_ms" else 100, 0.25 * observed)
        checks[key] = (
            n == len(rows) and mean is not None and abs(mean - observed) <= tolerance
        )
        comparisons[key] = {
            "server_ms": mean,
            "client_ms": observed,
            "tolerance_ms": tolerance,
            "server_count": n,
        }
    return {"checks": checks, "comparisons": comparisons, "requests": rows}


async def load(http, duration, concurrency, prompt):
    started = time.monotonic()
    end = started + duration
    rows = []

    async def worker():
        while time.monotonic() < end:
            row = await request(http, prompt)
            rows.append(row)
            if row["error"]:
                await asyncio.sleep(0.25)

    await asyncio.gather(*(worker() for _ in range(concurrency)))
    return started, end, rows


def gpu_sample():
    fields = "utilization.gpu,memory.used,power.draw,temperature.gpu"
    p = subprocess.run(
        [
            "nvidia-smi",
            "-i",
            "0",
            f"--query-gpu={fields}",
            "--format=csv,noheader,nounits",
        ],
        capture_output=True,
        text=True,
        timeout=2,
    )
    values = p.stdout.strip().split(",") if not p.returncode else []
    if len(values) != 4:
        return None

    def number(value):
        try:
            return float(value)
        except ValueError:
            return None

    return dict(
        zip(
            ("utilization_percent", "memory_mib", "power_w", "temperature_c"),
            map(number, values),
            strict=True,
        )
    )


async def measured(http, concurrency, prompt):
    _, _, warmup = await load(http, WARM, concurrency, prompt)
    if not any(not row["error"] for row in warmup):
        raise RuntimeError("No completed warm-up request")
    samples = []

    async def sampler():
        while True:
            stamp = time.monotonic()
            try:
                gpu = await asyncio.to_thread(gpu_sample)
            except (OSError, subprocess.TimeoutExpired):
                gpu = None
            try:
                gauges = (await metrics(http))["signals"]
            except (httpx.HTTPError, ValueError, KeyError):
                gauges = None
            samples.append((stamp, gpu, gauges))
            await asyncio.sleep(max(0, 2 - (time.monotonic() - stamp)))

    task = asyncio.create_task(sampler())
    try:
        start, end, rows = await load(http, WALL, concurrency, prompt)
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    return {
        "requests": rows,
        "window": [start, end],
        "samples": [x for x in samples if start <= x[0] < end],
        "provenance": PROVENANCE,
    }


def design():
    rng = random.Random(SEED)
    block_order = [(rep, block) for rep in range(1, 4) for block in ("default", "cap4")]
    rng.shuffle(block_order)
    for repeat, block in block_order:
        jobs = [
            (p, c)
            for p in ("short", "long")
            for c in ((1, 4, 8, 16) if block == "default" else (8, 16))
        ]
        rng.shuffle(jobs)
        yield block, [(f"{block}-{repeat}-{p}-{c}", p, c) for p, c in jobs]


def summary(records):
    groups = {}
    for row in records:
        groups.setdefault((row["block"], row["prompt"], row["concurrency"]), []).append(
            row
        )
    report = []
    for (block, prompt, concurrency), trials in sorted(groups.items()):
        valid = [x for t in trials for x in t.get("requests", []) if not x["error"]]
        complete = sum(
            len(
                [
                    x
                    for x in t.get("requests", [])
                    if not x["error"] and x["finished"] <= t["window"][1]
                ]
            )
            for t in trials
        )
        errors = Counter(
            x["error"] for t in trials for x in t.get("requests", []) if x["error"]
        )
        measured_runs = sum("window" in t for t in trials)
        latencies = {}
        for field in ("ttft_ms", "tpot_ms", "e2e_ms"):
            vals = [x[field] for x in valid]
            latencies[field] = {
                "n": len(vals),
                "median": statistics.median(vals) if vals else None,
                "p95": nearest_rank(vals, 0.95) if len(vals) >= 100 else None,
            }
        report.append(
            {
                "block": block,
                "prompt": prompt,
                "concurrency": concurrency,
                "runs": measured_runs,
                "failed_runs": len(trials) - measured_runs,
                "completed": len(valid),
                "errors": errors,
                "requests_per_second": complete / (WALL * measured_runs)
                if measured_runs
                else None,
                "output_tokens_per_second": complete * OUTPUT / (WALL * measured_runs)
                if measured_runs
                else None,
                "latency": latencies,
                "gpu_samples": sum(
                    sample[1] is not None
                    for t in trials
                    for sample in t.get("samples", [])
                ),
                "attempted": len(valid) + sum(errors.values()),
                "completed_in_window": complete,
                "prompt_tokens": sorted({x["input_tokens"] for x in valid}),
            }
        )
    return report


def interval(k, n):
    """Wilson score interval for a run-level proportion."""
    if not n:
        return None
    z = 1.959964
    p = k / n
    center = (p + z * z / (2 * n)) / (1 + z * z / n)
    radius = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / (1 + z * z / n)
    return [max(0, center - radius), min(1, center + radius)]


def classify(rows, injection, fixed_threshold_ms):
    """Replay the frozen decision rules in response-arrival order."""
    observed = sorted((r for r in rows if not r["error"]), key=lambda r: r["finished"])
    items = [
        InferenceTelemetry(
            request_id=uuid4(),
            timestamp_utc=datetime.fromtimestamp(r["finished"], timezone.utc),
            model_name=MODEL,
            tenant_id=None,
            task_category="other",
            success=True,
            end_to_end_latency_ms=r["e2e_ms"],
            provenance="measured" if PROVENANCE == "live-vllm" else "simulated",
        )
        for r in observed
    ]
    anomalies = detect_high_latency(items, window_size=20, threshold=3.5)
    cutoff = datetime.fromtimestamp(injection, timezone.utc)
    robust = [
        x.timestamp_utc.timestamp() for x in anomalies if x.timestamp_utc >= cutoff
    ]
    fixed = [
        r["finished"]
        for r in rows
        if r["finished"] >= injection
        and (r["error"] or r["e2e_ms"] >= fixed_threshold_ms)
    ]
    return {
        "delay_seconds": {
            "mad": min(robust) - injection if robust else None,
            "fixed": min(fixed) - injection if fixed else None,
        },
        "request_alarms": {"mad": len(robust), "fixed": len(fixed)},
        "observed_requests": sum(r["finished"] >= injection for r in rows),
    }


async def detected(http, kind, process, fixed_threshold_ms):
    async with asyncio.timeout(40):
        baseline = [(await request(http, "short")) for _ in range(20)]
    if any(x["error"] for x in baseline):
        raise ValueError("Detection baseline failed")
    injection = time.monotonic()
    if kind == "stop":
        await asyncio.to_thread(stop, process)
    _, _, rows = await load(
        http, 20, 16 if kind == "spike" else 1, "long" if kind == "long" else "short"
    )
    return {
        "kind": kind,
        "requests": baseline + rows,
        "injection": injection,
        **classify(baseline + rows, injection, fixed_threshold_ms),
    }


def detection_summary(records):
    out = {}
    for kind in ("normal", "spike", "long", "stop"):
        subset = [r for r in records if r["kind"] == kind]
        out[kind] = {}
        for method in ("mad", "fixed"):
            observed = [r for r in subset if "delay_seconds" in r]
            delays = sorted(
                r["delay_seconds"][method]
                for r in observed
                if r["delay_seconds"][method] is not None
            )
            out[kind][method] = {
                "planned": 15 if kind == "normal" else 5,
                "observed": len(observed),
                "alarms": len(delays),
                "wilson_95": interval(len(delays), len(observed)),
                "detected_delay_seconds": delays,
                "median_delay_seconds": statistics.median(delays) if delays else None,
                # The sample extremes cover a continuous population median with
                # probability 1 - 2*(1/2)^n under independent sampling.
                "conditional_median_delay_interval_at_least_95_seconds": [
                    delays[0],
                    delays[-1],
                ]
                if len(delays) >= 6
                else None,
                "observed_delay_range_seconds": [delays[0], delays[-1]]
                if delays
                else None,
            }
            if kind == "normal":
                n_requests = sum(r["observed_requests"] for r in observed)
                n_alarms = sum(r["request_alarms"][method] for r in observed)
                out[kind][method]["false_alarms_per_request"] = {
                    "alarms": n_alarms,
                    "requests": n_requests,
                    "rate": n_alarms / n_requests if n_requests else None,
                }
                out[kind][method]["false_alarms_per_run"] = {
                    "runs_with_alarm": len(delays),
                    "observed_runs": len(observed),
                    "rate": len(delays) / len(observed) if observed else None,
                }
    return out


def freeze_detection_threshold(output):
    config = output / "detection-threshold.json"
    if config.is_file():
        frozen = json.loads(config.read_text())
        threshold = frozen["fixed_threshold_ms"]
        if not math.isfinite(threshold) or threshold <= 0:
            raise ValueError("Invalid frozen detection threshold.")
        return threshold
    report = output / "gpu-summary.json"
    if not report.is_file():
        raise SystemExit("Finished GPU benchmark required before detection.")
    gpu = json.loads(report.read_text())
    if not gpu["complete"]:
        raise SystemExit("Finished GPU benchmark required before detection.")
    reference = next(
        (
            row
            for row in gpu["conditions"]
            if (row["block"], row["prompt"], row["concurrency"])
            == ("default", "short", 1)
        ),
        None,
    )
    median = reference["latency"]["e2e_ms"]["median"] if reference else None
    if (
        not reference
        or reference["runs"] != 3
        or median is None
        or not math.isfinite(median)
        or median <= 0
    ):
        raise SystemExit("Three measured short-prompt concurrency-1 windows required.")
    frozen = {"reference_median_e2e_ms": median, "fixed_threshold_ms": 2 * median}
    write_json(config, frozen)
    return frozen["fixed_threshold_ms"]


def run(root, phase):
    output = root / "results"
    deadline = int((root / "deadline").read_text()) - 120
    phase_clock = output / f"{phase}-start.json"
    if (
        phase == "detection"
        and not phase_clock.exists()
        and deadline + 120 - time.time() < 3600
    ):
        raise SystemExit("Detection requires at least 60 minutes remaining.")
    if phase == "detection":
        fixed_threshold_ms = freeze_detection_threshold(output)
    if not phase_clock.exists():
        write_json(phase_clock, {"started": time.time()})
    phase_limit = json.loads(phase_clock.read_text())["started"] + (
        GPU_PHASE_SECONDS if phase == "gpu" else 2700
    )
    deadline = min(deadline, phase_limit)

    def check_time(reserve=RUN_RESERVE):
        if time.time() + reserve >= deadline:
            raise SystemExit("Run time exhausted. Saved records remain on disk.")

    def one(name, meta, action):
        path = output / (name + ".json")
        if path.exists():
            return
        check_time()
        try:
            result = action()
        except ServerStartFailed:
            raise
        except Exception as exc:
            result = {"run_error": type(exc).__name__}
        write_json(path, {**meta, **result, "provenance": PROVENANCE})
        print(name, result.get("run_error", "saved"), flush=True)

    async def do(action, *args):
        async with client() as http:
            return await action(http, *args)

    if phase == "gpu":
        for block, jobs in design():
            pending = [j for j in jobs if not (output / (j[0] + ".json")).exists()]
            if not pending:
                continue
            try:
                with ready_server(root, pending[0][0], block, check_time):
                    for name, prompt, concurrency in pending:
                        one(
                            name,
                            {
                                "block": block,
                                "prompt": prompt,
                                "concurrency": concurrency,
                            },
                            lambda: asyncio.run(do(measured, concurrency, prompt)),
                        )
            except ServerStartFailed as exc:
                print(exc, flush=True)
        records = [
            json.loads((output / (name + ".json")).read_text())
            for _, jobs in design()
            for name, _, _ in jobs
            if (output / (name + ".json")).exists()
        ]
        groups = summary(records)
        matched = []
        for prompt in ("short", "long"):
            for concurrency in (8, 16):
                pair = [
                    r
                    for r in groups
                    if r["prompt"] == prompt and r["concurrency"] == concurrency
                ]
                if len(pair) == 2 and all(
                    r["runs"] == 3
                    and r["gpu_samples"] > 0
                    and not r["errors"]
                    and r["latency"]["e2e_ms"]["p95"] is not None
                    for r in pair
                ):
                    eligible = [
                        r for r in pair if r["latency"]["e2e_ms"]["p95"] <= LATENCY_MS
                    ]
                    ranked = sorted(
                        eligible,
                        key=lambda r: r["output_tokens_per_second"],
                        reverse=True,
                    )
                    winner = (
                        ranked[0]["block"]
                        if len(ranked) == 1
                        or (
                            len(ranked) == 2
                            and ranked[0]["output_tokens_per_second"]
                            > 1.1 * ranked[1]["output_tokens_per_second"]
                        )
                        else "no clear winner"
                    )
                else:
                    winner = "no clear winner"
                matched.append(
                    {"prompt": prompt, "concurrency": concurrency, "winner": winner}
                )
        write_json(
            output / "gpu-summary.json",
            {
                "complete": len(records) == sum(len(jobs) for _, jobs in design()),
                "conditions": groups,
                "matched_comparison": matched,
            },
        )
    else:
        kinds = ["normal"] * 15 + ["spike"] * 5 + ["long"] * 5 + ["stop"] * 5
        random.Random(SEED + 1).shuffle(kinds)
        with contextlib.ExitStack() as stack:
            process = None
            for index, kind in enumerate(kinds, 1):
                name = f"detection-{index:02}"
                if (output / (name + ".json")).exists():
                    continue

                def exercise():
                    nonlocal process
                    if process is None or process.poll() is not None:
                        stack.close()
                        process = stack.enter_context(
                            ready_server(root, name, "default", check_time)
                        )
                    return asyncio.run(do(detected, kind, process, fixed_threshold_ms))

                try:
                    one(name, {"kind": kind}, exercise)
                except ServerStartFailed as exc:
                    print(exc, flush=True)
                    break
        records = [
            json.loads((output / f"detection-{i:02}.json").read_text())
            for i in range(1, 31)
            if (output / f"detection-{i:02}.json").is_file()
        ]
        write_json(output / "detection-summary.json", detection_summary(records))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=["gpu", "detection"])
    args = parser.parse_args()
    root = workspace()
    os.umask(0o077)
    evidence = root / "results/smoke.json"
    report = json.loads(evidence.read_text()) if evidence.is_file() else {}
    if (
        report.get("source") != PROVENANCE
        or not report.get("checks")
        or not all(report["checks"].values())
        or not (root / "results/metrics-sanitized.prom").is_file()
    ):
        raise SystemExit("Passing smoke evidence required.")
    with (root / "campaign.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)

        def terminate(_signal, _frame):
            raise SystemExit("Termination requested. Saved runs are preserved.")

        signal.signal(signal.SIGTERM, terminate)
        run(root, args.phase)


if __name__ == "__main__":
    main()
