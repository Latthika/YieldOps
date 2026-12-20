"""Read GPU gauges from an explicitly selected DCGM exporter endpoint."""

import argparse
import json

import httpx

from yieldops.telemetry.dcgm import parse_dcgm_metrics


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="DCGM exporter /metrics URL")
    args = parser.parse_args()
    response = httpx.get(args.url, timeout=10, follow_redirects=False)
    response.raise_for_status()
    result = parse_dcgm_metrics(response.text)
    if not result["devices"]:
        parser.error("no supported GPU gauges found")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
