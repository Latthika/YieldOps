"""Read native vLLM gauges from an explicitly selected metrics endpoint."""

import argparse
import json

import httpx

from yieldops.telemetry.vllm import parse_vllm_metrics


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="vLLM /metrics URL")
    args = parser.parse_args()
    response = httpx.get(args.url, timeout=10, follow_redirects=False)
    response.raise_for_status()
    result = parse_vllm_metrics(response.text)
    if not result["series"]:
        parser.error("no supported vLLM gauges found")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
