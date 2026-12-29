"""Validate the real server measurements or inspect a Mac SSH tunnel."""

import argparse
import asyncio
import fcntl
import os
import time
from pathlib import Path

from scripts.vllm_campaign.campaign import (
    PROVENANCE,
    client,
    metrics,
    ready_server,
    request,
    verify_telemetry,
    workspace,
    write_json,
)


async def settled_metrics(http):
    deadline = asyncio.get_running_loop().time() + 5
    async with asyncio.timeout_at(deadline):
        while True:
            snapshot = await metrics(http)
            if all(
                snapshot["signals"][key]["value"] == 0
                for key in ("active_requests", "queue_depth")
            ):
                return snapshot
            await asyncio.sleep(0.25)


async def smoke(root, observe):
    if observe:
        async with client(port=18000) as http:
            snapshot = await metrics(http)
            print(snapshot["signals"])
        return
    deadline = min(time.time() + 900, int((root / "deadline").read_text()) - 120)

    def check_time(reserve):
        if time.time() + reserve >= deadline:
            raise SystemExit("Insufficient time for smoke startup and verification.")

    with ready_server(root, "smoke", "default", check_time):
        async with client() as http:
            # Warm up before counters. Isolated serial requests partition the deltas.
            if (await request(http, "short"))["error"]:
                raise RuntimeError("Warm-up failed")
            before = await metrics(http)
            rows = [await request(http, "short") for _ in range(5)]
            try:
                after = await settled_metrics(http)
            except TimeoutError as exc:
                write_json(
                    root / "results/smoke.json",
                    {"source": PROVENANCE, "checks": {"final_idle_gauges": False}},
                )
                raise RuntimeError(
                    "Running or waiting requests did not settle in 5 seconds"
                ) from exc
            report = verify_telemetry(before, after, rows)
            passed = all(report["checks"].values())
            print("Smoke checks:", report["checks"], flush=True)
            if passed:
                (root / "results/metrics-sanitized.prom").write_text(after["capture"])
            write_json(root / "results/smoke.json", {"source": PROVENANCE, **report})
            if not passed:
                raise RuntimeError("Telemetry comparisons failed")
            # Keep the verified session open for the two-minute Mac tunnel check.
            await asyncio.sleep(120)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--observe", action="store_true")
    args = parser.parse_args()
    if args.observe:
        asyncio.run(smoke(Path("."), True))
    else:
        root = workspace()
        os.umask(0o077)
        with (root / "campaign.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if (root / "results/smoke.json").exists():
                raise SystemExit(
                    "Smoke evidence already exists. Preserve it for review."
                )
            asyncio.run(smoke(root, False))
