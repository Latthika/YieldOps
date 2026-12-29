"""Offline rehearsal of the frozen vLLM campaign without cloud or model calls."""

import asyncio
import json
import os
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path

import httpx
import pytest

from scripts.vllm_campaign import campaign, smoke

SCRIPT_DIR = Path(campaign.__file__).parent


def fixture_server():
    counts = {"requests": 0}

    def handle(request):
        if request.url.path == "/metrics":
            tag = '{model_name="qwen-staging",engine="0"}'
            samples = {
                "vllm:num_requests_running": 0,
                "vllm:num_requests_waiting": 0,
                "vllm:kv_cache_usage_perc": 0.1,
                campaign.COUNTER: 32 * counts["requests"],
            }
            for name in campaign.HIST.values():
                samples[name + "_count"] = counts["requests"]
                samples[name + "_sum"] = 0.001 * counts["requests"]
            text = "\n".join(f"{name}{tag} {value}" for name, value in samples.items())
            return httpx.Response(200, text=text)
        assert request.url.path == "/v1/completions"
        payload = json.loads(request.content)
        assert (
            payload["stream"] and payload["max_tokens"] == payload["min_tokens"] == 32
        )
        counts["requests"] += 1
        frames = [
            {"choices": [{"text": "fixture"}]},
            {"choices": [], "usage": {"completion_tokens": 32, "prompt_tokens": 70}},
        ]
        return httpx.Response(
            200,
            text="".join(f"data: {json.dumps(x)}\n\n" for x in frames)
            + "data: [DONE]\n\n",
        )

    return httpx.MockTransport(handle)


def test_smoke_and_tunnel_observe(tmp_path, monkeypatch, capsys):
    (tmp_path / "results").mkdir()
    (tmp_path / "deadline").write_text(str(int(time.time()) + 7000))
    transport = fixture_server()
    monkeypatch.setattr(campaign, "PROVENANCE", "mock")
    monkeypatch.setattr(smoke, "PROVENANCE", "mock")

    def mock_client(port=8000):
        assert port in (8000, 18000)
        return httpx.AsyncClient(
            base_url=f"http://127.0.0.1:{port}", transport=transport
        )

    @contextmanager
    def mock_process(*args, **kwargs):
        yield None

    async def skip_wait(_):
        pass

    monkeypatch.setattr(smoke, "client", mock_client)
    monkeypatch.setattr(campaign, "server", mock_process)
    monkeypatch.setattr(smoke.asyncio, "sleep", skip_wait)
    asyncio.run(smoke.smoke(tmp_path, False))
    asyncio.run(smoke.smoke(tmp_path, True))
    report = json.loads((tmp_path / "results/smoke.json").read_text())
    assert report["source"] == "mock" and all(report["checks"].values())
    assert 'engine="0"' in (tmp_path / "results/metrics-sanitized.prom").read_text()
    assert "simulated" in capsys.readouterr().out


def test_matrix_resume_and_failure_continuation(tmp_path, monkeypatch):
    matrix = [entry for _, group in campaign.design() for entry in group]
    assert len(matrix) == len({name for name, _, _ in matrix}) == 36
    with (tmp_path / "deadline").open("w") as stream:
        stream.write(str(int(time.time()) + 7000))
    output = tmp_path / "results"
    output.mkdir()
    transport = fixture_server()
    monkeypatch.setattr(campaign, "PROVENANCE", "mock")
    monkeypatch.setattr(
        campaign,
        "client",
        lambda: httpx.AsyncClient(base_url="http://127.0.0.1", transport=transport),
    )

    @contextmanager
    def mock_process(*args):
        yield None

    monkeypatch.setattr(campaign, "server", mock_process)
    calls = []

    async def quick(http, concurrency, prompt):
        calls.append((concurrency, prompt))
        if len(calls) == 1:
            raise RuntimeError("synthetic failure")
        row = await campaign.request(http, prompt)
        return {
            "requests": [row],
            "window": [row["started"], row["finished"] + 1],
            "samples": [],
        }

    monkeypatch.setattr(campaign, "measured", quick)
    campaign.run(tmp_path, "gpu")
    before = {name: (output / f"{name}.json").read_bytes() for name, _, _ in matrix}
    assert len(calls) == 36 and sum(b"run_error" in x for x in before.values()) == 1
    campaign.run(tmp_path, "gpu")
    assert len(calls) == 36
    assert all(
        (output / f"{name}.json").read_bytes() == value
        for name, value in before.items()
    )
    report = json.loads((output / "gpu-summary.json").read_text())
    assert all(r["latency"]["e2e_ms"]["p95"] is None for r in report["conditions"])
    assert all(x["winner"] == "no clear winner" for x in report["matched_comparison"])


def test_detection_design_and_admission(tmp_path, monkeypatch):
    output = tmp_path / "results"
    output.mkdir()
    deadline = tmp_path / "deadline"
    deadline.write_text(str(int(time.time()) + 3500))
    with pytest.raises(SystemExit, match="60 minutes"):
        campaign.run(tmp_path, "detection")
    deadline.write_text(str(int(time.time()) + 7000))
    (output / "gpu-summary.json").write_text(
        json.dumps(
            {
                "complete": True,
                "conditions": [
                    {
                        "block": "default",
                        "prompt": "short",
                        "concurrency": 1,
                        "runs": 3,
                        "latency": {"e2e_ms": {"median": 50.0}},
                    }
                ],
            }
        )
    )
    transport = fixture_server()
    monkeypatch.setattr(
        campaign,
        "client",
        lambda: httpx.AsyncClient(base_url="http://127.0.0.1", transport=transport),
    )

    class Process:
        def poll(self):
            return None

    @contextmanager
    def process(*args):
        yield Process()

    monkeypatch.setattr(campaign, "server", process)

    async def run(http, kind, _, threshold):
        assert threshold == 100.0
        assert (output / "detection-threshold.json").is_file()
        assert not (await campaign.request(http, "short"))["error"]
        return {
            "delay_seconds": {
                "mad": None,
                "fixed": 1 if kind in {"stop", "normal"} else None,
            },
            "request_alarms": {
                "mad": 0,
                "fixed": 2 if kind in {"stop", "normal"} else 0,
            },
            "observed_requests": 5,
        }

    monkeypatch.setattr(campaign, "detected", run)
    campaign.run(tmp_path, "detection")
    report = json.loads((output / "detection-summary.json").read_text())
    assert report["normal"]["fixed"]["observed"] == 15
    assert report["stop"]["fixed"]["alarms"] == 5
    assert report["stop"]["mad"]["alarms"] == 0
    assert report["normal"]["fixed"]["false_alarms_per_run"]["rate"] == 1.0
    assert report["normal"]["fixed"]["false_alarms_per_request"] == {
        "alarms": 30,
        "requests": 75,
        "rate": 0.4,
    }
    frozen = (output / "detection-threshold.json").read_bytes()
    (output / "gpu-summary.json").unlink()
    campaign.run(tmp_path, "detection")
    assert (output / "detection-threshold.json").read_bytes() == frozen


def test_shell_scripts_fail_closed_on_missing_mount_and_missing_approval():
    setup = SCRIPT_DIR / "setup.sh"
    cleanup = SCRIPT_DIR / "cleanup.sh"
    for script in (setup, cleanup):
        subprocess.run(["bash", "-n", str(script)], check=True)
    assert subprocess.run(["bash", str(cleanup)], capture_output=True).returncode
    # Replace the literal mount only in a disposable script, so even a real VM can't be affected.
    sandbox = setup.read_text().replace(
        "mount=/mnt/yieldops", "mount=/__yieldops_nonexistent_test_mount__"
    )
    assert subprocess.run(
        ["bash", "-s", "--", "--approve-shutdown"],
        input=sandbox,
        text=True,
        capture_output=True,
    ).returncode


def test_causal_detection_handles_missing_responses():
    prior = [{"finished": float(i), "e2e_ms": 100.0, "error": None} for i in range(20)]
    stopped = [{"finished": 21.0, "e2e_ms": 5.0, "error": "ConnectError"}]
    assert campaign.classify(prior + stopped, 20, 90)["delay_seconds"] == {
        "mad": None,
        "fixed": 1.0,
    }
    slow = [{"finished": 23.0, "e2e_ms": 6000.0, "error": None}]
    assert campaign.classify(prior + slow, 20, 90)["delay_seconds"] == {
        "mad": 3.0,
        "fixed": 3.0,
    }


def test_setup_rejects_low_space_and_nonseparate_disk(tmp_path):
    bin_dir = tmp_path / "bin"
    mount = tmp_path / "disk"
    bin_dir.mkdir()
    mount.mkdir()
    for name, body in {
        "mountpoint": "exit 0",
        "stat": 'if [[ "$3" == / ]]; then echo 1; else echo "${MOCK_DEVICE}"; fi',
        "df": 'printf "available\\n%s\\n" "$MOCK_AVAILABLE"',
        "sudo": 'touch "$SHUTDOWN_MARKER"; exit 1',
    }.items():
        path = bin_dir / name
        path.write_text("#!/bin/bash\n" + body + "\n")
        path.chmod(0o700)
    script = (
        (SCRIPT_DIR / "setup.sh")
        .read_text()
        .replace("mount=/mnt/yieldops", f"mount={mount}")
    )
    marker = tmp_path / "shutdown"
    for device, space in (("1", "50000000000"), ("2", "29999999999")):
        env = dict(
            os.environ,
            PATH=f"{bin_dir}:{os.environ['PATH']}",
            MOCK_DEVICE=device,
            MOCK_AVAILABLE=space,
            SHUTDOWN_MARKER=str(marker),
        )
        result = subprocess.run(
            ["bash", "-s", "--", "--approve-shutdown"],
            input=script,
            text=True,
            capture_output=True,
            env=env,
        )
        assert (
            result.returncode and not marker.exists() and not (mount / "v06").exists()
        )


def test_summary_only_reports_p95_at_one_hundred():
    def record(n):
        return {
            "block": "default",
            "prompt": "short",
            "concurrency": 1,
            "window": [0, 60],
            "requests": [
                {
                    "error": None,
                    "finished": 10,
                    "input_tokens": 70,
                    "ttft_ms": 1,
                    "tpot_ms": 2,
                    "e2e_ms": 3,
                }
            ]
            * n,
        }

    assert campaign.summary([record(99)])[0]["latency"]["ttft_ms"]["p95"] is None
    assert campaign.summary([record(100)])[0]["latency"]["ttft_ms"]["p95"] == 1


def test_shell_setup_and_cleanup_rehearsal(tmp_path, monkeypatch):
    mount = tmp_path / "disk"
    tools = tmp_path / "mock-bin"
    mount.mkdir()
    tools.mkdir()
    source = mount / "source/scripts/vllm_campaign"
    source.mkdir(parents=True)
    (source / "requirements-linux-x86_64-py311.txt").write_text("mock pins")
    commands = {
        "mountpoint": "exit 0",
        "stat": 'if [[ "$3" == / ]]; then echo 1; else echo 2; fi',
        "df": "echo 50000000000",
        "uname": "echo x86_64",
        "date": 'echo "${MOCK_NOW:-1800000000}"',
        "flock": "exit 0",
        "cat": 'if [[ "$1" == /proc/sys/kernel/random/boot_id ]]; then echo mock-boot-id; else /bin/cat "$@"; fi',
        "awk": "echo 10",
        "nvidia-smi": "exit 0",
        "sudo": 'printf "%s\\n" "$*" >> "$MOCK_TRACE"',
        "python3.11": '[[ "$*" == "-IB -c import ensurepip" ]]',
        "sha256sum": 'echo "mock-hash $1"',
        "timeout": """
          [[ "$HOME" == "$MOCK_ROOT/home" && "$TMPDIR" == "$MOCK_ROOT/tmp" ]] || exit 1
          printf '%s\n' "$*" >> "$MOCK_STEPS"
          if [[ "$3" == -m && "$4" == venv ]]; then
              mkdir -p env/bin
              printf '#!/bin/bash\\nexit 0\\n' > env/bin/python
              chmod 700 env/bin/python
          elif [[ "$1" == 180 && ! -f .mock-probe-tried ]]; then
              touch .mock-probe-tried
              exit 42
          elif [[ "$1" == 600 ]]; then
              mkdir model
          fi
        """,
    }
    for name, body in commands.items():
        path = tools / name
        path.write_text("#!/bin/bash\n" + body + "\n")
        path.chmod(0o700)
    monkeypatch.setenv("MOCK_ROOT", str(mount / "v06"))
    trace = tmp_path / "trace"
    monkeypatch.setenv("MOCK_TRACE", str(trace))
    steps = tmp_path / "steps"
    monkeypatch.setenv("MOCK_STEPS", str(steps))
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    monkeypatch.setenv("HF_TOKEN", "synthetic")
    for script, args in (
        ("setup.sh", ["--approve-shutdown", "1799999950"]),
        ("cleanup.sh", ["--shutdown"]),
    ):
        local_script = (
            (SCRIPT_DIR / script)
            .read_text()
            .replace("/mnt/yieldops", str(mount))
            .replace("/usr/bin/python3.11", str(tools / "python3.11"))
        )
        # Only the disposable copy can see the fake scheduling and install tools.
        local_script = f'export PATH="{tools}:$PATH"\n' + local_script
        if script == "setup.sh":
            command = ["bash", "-s", "--", *args]
            failed = subprocess.run(command, input=local_script, text=True)
            assert failed.returncode == 42
            original_clock = (mount / "v06/setup-clock").read_bytes()
            monkeypatch.setenv("MOCK_NOW", "1800003000")
            expired = subprocess.run(command, input=local_script, text=True)
            assert expired.returncode != 0
            monkeypatch.setenv("MOCK_NOW", "1800000040")
            subprocess.run(command, input=local_script, text=True, check=True)
            assert (mount / "v06/setup-clock").read_bytes() == original_clock
        else:
            subprocess.run(
                ["bash", "-s", "--", *args], input=local_script, text=True, check=True
            )
    root = mount / "v06"
    assert (root / "setup-complete").is_file() and (root / "model").is_dir()
    assert (root / "results/environment.txt").is_file()
    assert int((root / "deadline").read_text()) <= 1799999950 + 10800
    assert "synthetic" not in (root / "environment.sh").read_text()
    first, second = trace.read_text().splitlines()
    assert first.startswith("-n /sbin/shutdown -P +178 ")
    assert second == "-n /sbin/shutdown -P now YieldOps GPU campaign complete"

    commands_run = steps.read_text().splitlines()
    assert sum("venv env" in line for line in commands_run) == 1
    assert sum("--no-deps --require-hashes" in line for line in commands_run) == 1
    assert "VLLM_ATTENTION_BACKEND=TRITON_ATTN" in (root / "environment.sh").read_text()
    assert "90 env/bin/python -I -m pip check" in commands_run
    assert commands_run.count("180 env/bin/python -IB -") == 2


def test_failed_server_starts_preserve_pending_windows(tmp_path, monkeypatch):
    output = tmp_path / "results"
    output.mkdir()
    (tmp_path / "deadline").write_text(str(int(time.time()) + 10000))
    monkeypatch.setattr(
        campaign, "design", lambda: [("default", [("fixture", "short", 1)])]
    )
    calls = []

    @contextmanager
    def startup(*_):
        calls.append(True)
        if len(calls) < 3:
            raise RuntimeError("mock start failure")
        yield None

    async def measured(*_):
        return {"window": [0, 60], "requests": [], "samples": []}

    monkeypatch.setattr(campaign, "server", startup)
    monkeypatch.setattr(campaign, "measured", measured)
    monkeypatch.setattr(
        campaign, "client", lambda: httpx.AsyncClient(transport=fixture_server())
    )
    campaign.run(tmp_path, "gpu")
    assert not (output / "fixture.json").exists()
    starts = sorted(
        json.loads(f.read_text())["attempt"]
        for f in output.glob("*.start-failure.json")
    )
    assert starts == [1, 2]
    clock = (output / "gpu-start.json").read_bytes()
    campaign.run(tmp_path, "gpu")
    assert len(calls) == 3
    assert (output / "fixture.json").is_file()
    assert (output / "gpu-start.json").read_bytes() == clock


def test_gpu_phase_uses_75_minutes_and_reserves_start_time(tmp_path, monkeypatch):
    output = tmp_path / "results"
    output.mkdir()
    (tmp_path / "deadline").write_text("20000")
    (output / "gpu-start.json").write_text('{"started": 10000}')
    monkeypatch.setattr(campaign.time, "time", lambda: 14000)
    monkeypatch.setattr(
        campaign, "design", lambda: [("default", [("fixture", "short", 1)])]
    )
    reserves = []

    @contextmanager
    def startup(root, name, block, check_time):
        check_time(410)
        with pytest.raises(SystemExit, match="time exhausted"):
            check_time(501)
        reserves.append(True)
        raise campaign.ServerStartFailed("mock")
        yield

    monkeypatch.setattr(campaign, "ready_server", startup)
    campaign.run(tmp_path, "gpu")
    assert reserves


def test_smoke_waits_for_both_gauges_and_times_out(monkeypatch):
    snapshots = iter([(1, 0), (0, 1), (0, 0)])
    original_sleep = asyncio.sleep

    async def scrape(_):
        active, queue = next(snapshots)
        return {
            "signals": {
                "active_requests": {"value": active},
                "queue_depth": {"value": queue},
            }
        }

    async def yield_now(_):
        await original_sleep(0)

    monkeypatch.setattr(smoke, "metrics", scrape)
    monkeypatch.setattr(smoke.asyncio, "sleep", yield_now)
    assert (
        asyncio.run(smoke.settled_metrics(None))["signals"]["queue_depth"]["value"] == 0
    )
    original_timeout = asyncio.timeout_at

    async def blocked(_):
        await original_sleep(1)

    def quick_deadline(deadline):
        loop = asyncio.get_running_loop()
        assert 4.9 < deadline - loop.time() <= 5
        return original_timeout(loop.time() + 0.001)

    monkeypatch.setattr(smoke, "metrics", blocked)
    monkeypatch.setattr(smoke.asyncio, "timeout_at", quick_deadline)
    with pytest.raises(TimeoutError):
        asyncio.run(smoke.settled_metrics(None))


def test_dependency_lock_has_exact_binary_and_hashes():
    import re

    content = (SCRIPT_DIR / "requirements-linux-x86_64-py311.txt").read_text()
    assert "--exclude-newer 2025-12-01T00:00:00Z" in content
    assert "--python-platform x86_64-manylinux_2_36" in content
    assert "--python-version 3.11" in content
    blocks = re.split(r"\n(?=[a-z][^\n]*(?:==| @ ))", content)[1:]
    assert len(blocks) > 100
    assert all(re.search(r"--hash=sha256:[0-9a-f]{64}", block) for block in blocks)
    assert "torch-2.9.0%2Bcu128-cp311-cp311" in content
    assert "vllm==0.11.2" in content
    assert "ea473bd4fde06940fe3f681a00476060652f62b3279ef11aaffac5768856cfe8" in content
