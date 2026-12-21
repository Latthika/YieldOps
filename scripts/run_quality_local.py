"""Evaluate the already cached Qwen checkpoint on the fixed development sample.

Requires a separately started loopback MLX server. This command cannot call cloud APIs.
"""

import argparse
import json
import time
from pathlib import Path
from urllib.parse import urlparse

from yieldops.common.schemas import InferenceRequest
from yieldops.evaluation.banking77 import (
    development_split,
    digest,
    normalize,
    protocol,
    read_verified,
    stratified_sample,
)
from yieldops.evaluation.quality_prompt import (
    MAX_OUTPUT_TOKENS,
    classification_prompt,
    parse_classification,
)
from yieldops.evaluation.quality_report import compact_metrics
from yieldops.evaluation.quality_routing import Outcome, summarize
from yieldops.inference.errors import InferenceBackendError
from yieldops.inference.openai_compatible import OpenAICompatibleBackend

ROOT = Path(__file__).resolve().parents[1]
MODEL = "mlx-community/Qwen2.5-0.5B-Instruct-4bit"
REVISION = "a5339a4131f135d0fdc6a5c8b5bbed2753bbe0f3"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:18081")
    parser.add_argument("--snapshot", type=Path, required=True)
    args = parser.parse_args()
    if args.snapshot.name != REVISION or not (args.snapshot / "config.json").is_file():
        raise ValueError("pinned local snapshot required")
    url = urlparse(args.base_url)
    if (
        url.scheme != "http"
        or url.hostname != "127.0.0.1"
        or url.username
        or url.password
        or url.path not in ("", "/")
        or url.query
        or url.fragment
    ):
        raise ValueError("only unauthenticated IPv4 loopback HTTP is permitted")
    config = protocol()
    rows = read_verified("train", ROOT / ".cache/banking77", config)
    train, dev = development_split(rows, config["seed"])
    labels = tuple(sorted({r["category"] for r in train}))
    sample = stratified_sample(dev, config["seed"], 1)
    backend = OpenAICompatibleBackend(args.base_url, timeout_seconds=30)
    outcomes, truth, elapsed = [], [], []
    for row in sample:
        request = InferenceRequest(
            experiment_id=config["experiment_id"],
            model_name="default_model",
            prompt=classification_prompt(row["text"], labels),
            task_category="classification",
            max_output_tokens=MAX_OUTPUT_TOKENS,
            temperature=0,
            top_p=1,
        )
        tick = time.perf_counter()
        try:
            response = backend.infer(request)
            t = response.telemetry
            if (
                t.provenance != "measured"
                or not t.success
                or t.end_to_end_latency_ms is None
            ):
                raise ValueError("missing measured inference")
            label = parse_classification(response.output, labels)
            outcomes.append(
                Outcome(
                    label,
                    t.end_to_end_latency_ms,
                    input_tokens=t.input_tokens,
                    output_tokens=t.output_tokens,
                    ttft_ms=t.ttft_ms,
                    output_tokens_per_second=t.output_tokens_per_second,
                )
            )
        except InferenceBackendError as exc:
            outcomes.append(
                Outcome(None, exc.telemetry.end_to_end_latency_ms or 0, failed=True)
            )
        elapsed.append((time.perf_counter() - tick) * 1000)
        truth.append(row["category"])
    report = {
        "experiment_id": config["experiment_id"],
        "condition": "E2",
        "model": MODEL,
        "model_revision_expected": REVISION,
        "revision_verification": "Pinned local snapshot path supplied to server and request",
        "split": "development_balanced_one_per_class",
        "dataset_sha256": config["dataset"]["train_sha256"],
        "seed": config["seed"],
        "timing": "Sequential streaming adapter timings; failures use observed adapter latency",
        "local_energy_cost": "unmeasured",
        "cloud_requests": 0,
        "heldout_evaluated": False,
        "metrics": compact_metrics(summarize(truth, outcomes, labels)),
        "paired_outcomes": [
            {
                "id": digest(normalize(row["text"]).encode()),
                "truth": row["category"],
                "prediction": o.label,
                "latency_ms": o.latency_ms,
                "failed": o.failed,
            }
            for row, o in zip(sample, outcomes, strict=True)
        ],
    }
    path = ROOT / "experiments/quality_v03/results/dev_qwen05b.json"
    path.write_text(json.dumps(report, indent=2) + "\n")
    print(
        json.dumps(
            {
                k: report["metrics"][k]
                for k in (
                    "sample_count",
                    "accuracy",
                    "macro_f1",
                    "failure_rate",
                    "p95_latency_ms",
                )
            }
        )
    )
    print("Report SHA256:", digest(path.read_bytes()))


if __name__ == "__main__":
    main()
