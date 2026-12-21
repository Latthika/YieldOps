"""Run the pinned local model on the held-out sample after policy freeze."""

import argparse
import json
import os
from pathlib import Path
from urllib.parse import urlparse

import httpx

from scripts.quality_live import ROOT, STATE, fingerprint, write_new
from scripts.run_quality_local import REVISION
from yieldops.common.schemas import InferenceRequest
from yieldops.evaluation.banking77 import digest, normalize, protocol
from yieldops.evaluation.quality_live import prepare
from yieldops.evaluation.quality_prompt import (
    classification_prompt,
    parse_classification,
)
from yieldops.inference.errors import InferenceBackendError
from yieldops.inference.openai_compatible import OpenAICompatibleBackend


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--base-url", default="http://127.0.0.1:18081")
    args = parser.parse_args()
    os.umask(0o077)
    url = urlparse(args.base_url)
    if (
        url.scheme != "http"
        or url.hostname != "127.0.0.1"
        or url.path not in ("", "/")
        or url.username
        or url.password
        or url.query
        or url.fragment
    ):
        raise SystemExit("Only loopback HTTP is permitted.")
    if args.snapshot.name != REVISION or not (args.snapshot / "config.json").is_file():
        raise SystemExit("Pinned cached snapshot required.")
    frozen = json.loads((STATE / "policy.json").read_text())
    if frozen["fingerprint"] != fingerprint():
        raise SystemExit("Frozen policy fingerprint changed.")
    samples, _, labels, _ = prepare(protocol(), ROOT / ".cache/banking77")
    client = httpx.Client(timeout=30, trust_env=False)
    backend = OpenAICompatibleBackend(args.base_url, timeout_seconds=30, client=client)
    outcomes = {}
    try:
        for row in samples["heldout"]:
            key = digest(normalize(row["text"]).encode())
            request = InferenceRequest(
                experiment_id="yieldops-v03-banking77-live-v1",
                model_name="default_model",
                prompt=classification_prompt(row["text"], labels),
                task_category="classification",
                max_output_tokens=32,
                temperature=0,
                top_p=1,
                stream=True,
            )
            try:
                response = backend.infer(request)
                t = response.telemetry
                if (
                    t.provenance != "measured"
                    or not t.success
                    or t.end_to_end_latency_ms is None
                ):
                    raise ValueError("missing local evidence")
                outcomes[key] = {
                    "label": parse_classification(response.output, labels),
                    "latency_ms": t.end_to_end_latency_ms,
                    "input_tokens": t.input_tokens,
                    "output_tokens": t.output_tokens,
                    "ttft_ms": t.ttft_ms,
                    "output_tokens_per_second": t.output_tokens_per_second,
                }
            except InferenceBackendError as exc:
                outcomes[key] = {
                    "label": None,
                    "latency_ms": exc.telemetry.end_to_end_latency_ms or 0,
                    "failed": True,
                }
    finally:
        client.close()
    write_new(STATE / "heldout-qwen.json", outcomes)
    print("Held-out local results saved privately.")


if __name__ == "__main__":
    main()
