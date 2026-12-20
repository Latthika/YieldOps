"""Run two explicitly authorized paid Claude requests and print metadata only."""

import argparse
import json

from yieldops.common.schemas import InferenceRequest
from yieldops.inference.anthropic import AnthropicBackend
from yieldops.inference.errors import InferenceBackendError


def run(backend: AnthropicBackend) -> list[dict]:
    results = []
    for stream in (False, True):
        try:
            result = backend.infer(
                InferenceRequest(
                    prompt="Reply with the word ready.",
                    model_name=backend.model,
                    max_output_tokens=32,
                    stream=stream,
                    experiment_id="v02-cloud-benchmark",
                )
            )
            results.append(
                {
                    "stream": stream,
                    "telemetry": result.telemetry.model_dump(mode="json"),
                }
            )
        except InferenceBackendError as exc:
            results.append(
                {"stream": stream, "telemetry": exc.telemetry.model_dump(mode="json")}
            )
            break
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--approve-paid-calls", action="store_true")
    parser.add_argument("--model", required=True)
    parser.add_argument("--cap-usd", type=float, required=True)
    args = parser.parse_args()
    if not args.approve_paid_calls:
        parser.error("explicit approval is required before paid calls")
    import os

    backend = AnthropicBackend(
        os.environ.get("ANTHROPIC_API_KEY", ""), args.model, args.cap_usd, max_retries=0
    )
    try:
        results = run(backend)
    finally:
        backend.close()
    print(json.dumps(results, indent=2))
    if len(results) != 2 or any(not r["telemetry"]["success"] for r in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
