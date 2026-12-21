"""Run one separately approved nonstreaming schema request."""

import argparse
import json
import os

import httpx

from scripts.benchmark_anthropic import CAP_USD, MODEL, STATE, run_one
from scripts.nonstream_authorization import (
    AUTHORIZATION,
    AuthorizationUnavailable,
    reserve_once,
)
from yieldops.inference.anthropic import PRICES, AnthropicBackend
from yieldops.telemetry.prometheus import PrometheusMetrics
from yieldops.telemetry.store import SQLiteTelemetryStore


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--approve-one-nonstream", action="store_true")
    args = parser.parse_args()
    if not args.approve_one_nonstream:
        parser.error("explicit authorization required")
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not key:
        parser.error("ANTHROPIC_API_KEY unavailable; no request sent")
    ledger = STATE / "budget.sqlite3"
    if not ledger.is_file():
        parser.error("existing ledger required")
    price = PRICES[MODEL]

    def reserve_request(request: httpx.Request) -> None:
        body = json.loads(request.content)
        if body.get("stream") is not False or "output_config" not in body:
            raise AuthorizationUnavailable("unexpected_request")
        prompt = body["messages"][0]["content"]
        ceiling = (
            (
                len(prompt.encode())
                + len(json.dumps(body["output_config"]).encode())
                + 1024
            )
            * price.input_per_million
            + body["max_tokens"] * price.output_per_million
        ) / 1_000_000
        reserve_once(ledger, MODEL, ceiling)

    store = SQLiteTelemetryStore(STATE / "telemetry.sqlite3")
    try:
        try:
            with httpx.Client(
                timeout=30,
                trust_env=False,
                follow_redirects=False,
                event_hooks={"request": [reserve_request]},
            ) as client:
                backend = AnthropicBackend(
                    key, MODEL, CAP_USD, max_retries=0, client=client
                )
                result = run_one(backend, store, PrometheusMetrics(), stream=False)
        except AuthorizationUnavailable as exc:
            parser.error(str(exc))
        report = {"authorization": AUTHORIZATION, "result": result}
        import datetime

        name = (
            "nonstream-results-"
            + datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
            + ".json"
        )
        fd = os.open(STATE / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as output:
            json.dump(report, output, indent=2)
            output.write("\n")
        print(json.dumps(report, indent=2))
        if not result["validated"]:
            raise SystemExit(1)
    finally:
        store.close()


if __name__ == "__main__":
    main()
