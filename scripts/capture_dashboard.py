"""Capture a loopback Grafana dashboard using Chrome's debugging protocol."""

import asyncio
import base64
import json
import subprocess
import time
from pathlib import Path

import httpx

from scripts.verify_prometheus_scrape import free_port, stop


def capture(chrome: Path, url: str, directory: Path) -> bytes:
    """Wait for real browser rendering and capture the visible viewport."""
    port = free_port()
    process = subprocess.Popen(
        [
            str(chrome),
            "--headless",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-background-networking",
            f"--user-data-dir={directory / 'chrome-profile'}",
            f"--remote-debugging-port={port}",
            "--window-size=1440,1100",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline and process.poll() is None:
            try:
                pages = httpx.get(
                    f"http://127.0.0.1:{port}/json/list", timeout=1
                ).json()
                page = next(p for p in pages if p["type"] == "page")
                return asyncio.run(_capture(page["webSocketDebuggerUrl"], url))
            except (httpx.HTTPError, StopIteration):
                time.sleep(0.2)
        raise RuntimeError("Chrome debugging endpoint unavailable")
    finally:
        stop(process)


async def _capture(endpoint: str, url: str) -> bytes:
    from websockets.asyncio.client import connect

    async with connect(endpoint, max_size=20_000_000) as socket:
        sequence = 0

        async def command(method: str, params: dict) -> dict:
            nonlocal sequence
            sequence += 1
            current = sequence
            await socket.send(
                json.dumps({"id": current, "method": method, "params": params})
            )
            while True:
                message = json.loads(await asyncio.wait_for(socket.recv(), timeout=20))
                if message.get("id") == current:
                    if "error" in message:
                        raise RuntimeError(str(message["error"]))
                    return message["result"]

        await command("Page.enable", {})
        await command("Network.enable", {})
        await command(
            "Emulation.setDeviceMetricsOverride",
            {
                "width": 1440,
                "height": 1100,
                "deviceScaleFactor": 1,
                "mobile": False,
            },
        )
        await command("Page.navigate", {"url": url})
        await asyncio.sleep(10)
        state = await command(
            "Runtime.evaluate",
            {
                "expression": """JSON.stringify({
                    text: document.body.innerText,
                    requests: performance.getEntriesByType('resource')
                        .filter(x => x.name.includes('/api/'))
                        .map(x => ({url: x.name.split('?')[0], status: x.responseStatus}))
                })""",
                "returnByValue": True,
            },
        )
        if "Inference request rate" not in state.get("result", {}).get("value", ""):
            raise RuntimeError("Grafana dashboard panels did not render")
        if (
            '"No data"' in state["result"]["value"]
            or "No data" in json.loads(state["result"]["value"])["text"]
        ):
            raise RuntimeError("Grafana dashboard rendered empty panels")
        result = await command("Page.captureScreenshot", {"format": "png"})
        return base64.b64decode(result["data"])
