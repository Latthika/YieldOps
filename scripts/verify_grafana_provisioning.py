"""Verify Grafana file provisioning with a temporary native server."""

from __future__ import annotations

import argparse
import json
import os
import secrets
import subprocess
import tempfile
import time
from pathlib import Path

import httpx

from scripts.verify_prometheus_scrape import (
    ROOT,
    free_port,
    stop,
    wait_for,
)
from scripts.verify_prometheus_scrape import verify as verify_scrape


def verify(
    home: Path,
    prometheus_url: str | None = None,
    *,
    chrome: Path | None = None,
    screenshot: Path | None = None,
) -> dict[str, object]:
    if bool(chrome) != bool(screenshot):
        raise ValueError("provide both Chrome and a new screenshot path")
    if screenshot and screenshot.exists():
        raise ValueError("screenshot already exists")
    with tempfile.TemporaryDirectory(prefix="yieldops-grafana-") as temporary:
        directory = Path(temporary)
        provisioning = directory / "provisioning"
        (provisioning / "datasources").mkdir(parents=True)
        (provisioning / "dashboards").mkdir()
        datasource = (
            ROOT / "monitoring/grafana/provisioning/datasources/prometheus.yml"
        ).read_text()
        datasource = datasource.replace(
            "http://prometheus:9090", prometheus_url or "http://127.0.0.1:9090"
        )
        (provisioning / "datasources/prometheus.yml").write_text(datasource)
        provider = (
            ROOT / "monitoring/grafana/provisioning/dashboards/provider.yml"
        ).read_text()
        provider = provider.replace(
            "/var/lib/grafana/dashboards", str(ROOT / "dashboards")
        )
        (provisioning / "dashboards/provider.yml").write_text(provider)
        port = free_port()
        password = secrets.token_urlsafe(32)
        environment = os.environ.copy()
        for name in list(environment):
            if name.startswith("GF_"):
                del environment[name]
        environment.update(
            GF_PATHS_DATA=str(directory / "data"),
            GF_PATHS_LOGS=str(directory / "logs"),
            GF_PATHS_PROVISIONING=str(provisioning),
            GF_SERVER_HTTP_ADDR="127.0.0.1",
            GF_SERVER_HTTP_PORT=str(port),
            GF_SECURITY_ADMIN_PASSWORD=password,
            GF_ANALYTICS_REPORTING_ENABLED="false",
            GF_ANALYTICS_CHECK_FOR_UPDATES="false",
            GF_USERS_ALLOW_SIGN_UP="false",
            GF_PATHS_PLUGINS=str(directory / "plugins"),
            GF_PLUGINS_PREINSTALL_DISABLED="true",
            GF_PLUGINS_CHECK_FOR_UPDATES="false",
        )
        if chrome:
            # The temporary server binds to loopback and is stopped in finally.
            environment.update(
                GF_AUTH_ANONYMOUS_ENABLED="true",
                GF_AUTH_ANONYMOUS_ORG_ROLE="Viewer",
            )
        log = (directory / "server.log").open("w")
        process = subprocess.Popen(
            [str(home / "bin/grafana"), "server", "--homepath", str(home)],
            env=environment,
            stdout=log,
            stderr=log,
        )
        try:
            base = f"http://127.0.0.1:{port}"
            wait_for(f"{base}/api/health", process, timeout=40)
            with httpx.Client(
                base_url=base, auth=("admin", password), timeout=5
            ) as client:
                source = client.get("/api/datasources/uid/prometheus")
                source.raise_for_status()
                dashboard = client.get("/api/dashboards/uid/yieldops-inference")
                dashboard.raise_for_status()
                payload = dashboard.json()["dashboard"]
                expected = json.loads(
                    (ROOT / "dashboards/yieldops-inference.json").read_text()
                )
                if source.json()["type"] != "prometheus" or len(
                    payload["panels"]
                ) != len(expected["panels"]):
                    raise RuntimeError("provisioned dashboard or datasource differs")
                result = {
                    "datasource_provisioned": True,
                    "dashboard_provisioned": True,
                    "panel_count": len(payload["panels"]),
                }
                if prometheus_url:
                    for panel in payload["panels"]:
                        for target in panel["targets"]:
                            response = client.get(
                                "/api/datasources/proxy/uid/prometheus/api/v1/query",
                                params={"query": target["expr"]},
                            )
                            response.raise_for_status()
                            if not response.json()["data"]["result"]:
                                raise RuntimeError(
                                    "Grafana data source query returned no data"
                                )
                    result["dashboard_queries_via_grafana"] = len(payload["panels"])
                if chrome and screenshot:
                    from scripts.capture_dashboard import capture

                    # Grafana's range query uses a minimum 15-second step.
                    # Allow multiple steps of samples before opening the page.
                    if prometheus_url:
                        time.sleep(35)
                    image = capture(
                        chrome,
                        f"{base}/d/yieldops-inference?orgId=1&kiosk&from=now-2m&to=now",
                        directory,
                    )
                    if len(image) < 1000:
                        raise RuntimeError(
                            "Chrome did not produce a dashboard screenshot"
                        )
                    with screenshot.open("xb") as output:
                        output.write(image)
                    result["browser_screenshot_captured"] = True
                return result
        finally:
            stop(process)
            log.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", required=True, type=Path)
    parser.add_argument("--prometheus", type=Path)
    parser.add_argument("--promtool", type=Path)
    parser.add_argument("--chrome", type=Path)
    parser.add_argument("--screenshot", type=Path)
    args = parser.parse_args()
    if bool(args.prometheus) != bool(args.promtool):
        parser.error("provide both --prometheus and --promtool")
    if bool(args.chrome) != bool(args.screenshot):
        parser.error("provide both --chrome and --screenshot")
    if args.prometheus:
        result = verify_scrape(
            args.prometheus.resolve(),
            args.promtool.resolve(),
            lambda url: verify(
                args.home.resolve(), url, chrome=args.chrome, screenshot=args.screenshot
            ),
            sustained=bool(args.chrome),
        )
    else:
        result = verify(
            args.home.resolve(), chrome=args.chrome, screenshot=args.screenshot
        )
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
