"""Evaluate fixed-reference tasks through the YieldOps inference API."""

import argparse
import hashlib
import json
import os
from collections import defaultdict
from pathlib import Path
from statistics import mean

import httpx

from yieldops.evaluation.task_metrics import (
    extraction_metrics,
    question_answer_metrics,
    summarization_metrics,
)

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = ROOT / "datasets/synthetic/task_quality_eval.jsonl"


def evaluate(client: httpx.Client, examples: list[dict], model: str) -> dict:
    if not examples or len({item["id"] for item in examples}) != len(examples):
        raise ValueError("examples must have unique IDs")
    scorers = {
        "structured_extraction": extraction_metrics,
        "summarization": summarization_metrics,
        "question_answering": question_answer_metrics,
    }
    for item in examples:
        if item["task"] not in scorers or not item["prompt"]:
            raise ValueError("invalid task or empty prompt")
        reference_type = dict if item["task"] == "structured_extraction" else str
        if not isinstance(item["reference"], reference_type) or not item["reference"]:
            raise ValueError("invalid reference")
    scores = defaultdict(list)
    provenance = set()
    for item in examples:
        response = client.post(
            "/v1/inference",
            json={
                "prompt": item["prompt"],
                "model_name": model,
                "task_category": item["task"],
                "temperature": 0,
                "max_output_tokens": 128,
            },
        )
        response.raise_for_status()
        payload = response.json()
        if payload.get("model_name") != model:
            raise ValueError("served model differs from the requested model")
        provenance.add(payload["telemetry"]["provenance"])
        scores[item["task"]].append(
            scorers[item["task"]](item["reference"], payload["output"])
        )
    return {
        "model": model,
        "backend_provenance": sorted(provenance),
        "metric_provenance": "measured" if provenance == {"measured"} else "unverified",
        "dataset_provenance": "requires independent verification",
        "tasks": {
            task: {
                "sample_count": len(rows),
                "mean_metrics": {
                    key: mean(row[key] for row in rows) for key in rows[0]
                },
            }
            for task, rows in sorted(scores.items())
        },
        "limits": "Reference overlap cannot establish factual accuracy or semantic quality.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--model-revision", help="Pinned model revision, when known")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output already exists")
    examples = [
        json.loads(line)
        for line in args.dataset.read_text().splitlines()
        if line.strip()
    ]
    token = os.environ.get("YIELDOPS_CLIENT_API_KEY", "")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    with httpx.Client(base_url=args.base_url, headers=headers, timeout=60) as client:
        result = evaluate(client, examples, args.model)
    result["dataset_provenance"] = (
        "synthetic" if args.dataset.resolve() == DEFAULT_DATASET else "unknown"
    )
    result["dataset_sha256"] = hashlib.sha256(args.dataset.read_bytes()).hexdigest()
    result["model_revision"] = args.model_revision
    result["generation_settings"] = {
        "temperature": 0,
        "max_output_tokens": 128,
        "top_p": 1.0,
    }
    with args.output.open("x") as output:
        output.write(json.dumps(result, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
