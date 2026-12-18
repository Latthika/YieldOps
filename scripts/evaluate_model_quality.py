"""Evaluate fixed-label quality on a synthetic dataset without saving model outputs."""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

import httpx

from yieldops.evaluation.classification import LABELS, classification_metrics, parse_label

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = ROOT / "datasets/synthetic/classification_quality_eval.jsonl"
DEFAULT_JSON = ROOT / "experiments/results/model_quality_synthetic.json"
DEFAULT_MARKDOWN = ROOT / "experiments/results/model_quality_synthetic.md"


def load_examples(path: Path) -> list[dict[str, str]]:
    """Load and validate JSONL examples with a unique ID and known expected label."""
    examples = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    identifiers = [item.get("id") for item in examples]
    if not examples or any(not isinstance(value, str) or not value for value in identifiers):
        raise ValueError("dataset must contain examples with non-empty string IDs")
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("dataset example IDs must be unique")
    for item in examples:
        if item.get("label") not in LABELS:
            raise ValueError(f"example {item['id']} has an unknown expected label")
        if not isinstance(item.get("prompt"), str) or not item["prompt"].strip():
            raise ValueError(f"example {item['id']} has no prompt")
    return examples


async def evaluate(
    base_url: str,
    examples: list[dict[str, str]],
    *,
    model_name: str,
    max_output_tokens: int = 12,
) -> dict[str, object]:
    """Send requests one at a time; return aggregate quality and request outcomes only."""
    predictions: list[str | None] = []
    failures = 0
    async with httpx.AsyncClient(base_url=base_url, timeout=60.0) as client:
        for item in examples:
            prompt = (
                "Classify the support request into exactly one category. "
                "Return exactly one label: billing, technical_support, account_access, or general.\n"
                f"Request: {item['prompt']}"
            )
            try:
                response = await client.post(
                    "/v1/inference",
                    json={
                        "prompt": prompt,
                        "model_name": model_name,
                        "task_category": "classification",
                        "max_output_tokens": max_output_tokens,
                        "temperature": 0.0,
                        "top_p": 1.0,
                    },
                )
                if response.status_code != 200:
                    failures += 1
                    predictions.append(None)
                    continue
                predictions.append(parse_label(response.json().get("output", "")))
            except (httpx.HTTPError, ValueError):
                failures += 1
                predictions.append(None)

    metrics = classification_metrics(
        (item["label"] for item in examples), predictions
    )
    return {
        "experiment": "synthetic fixed-label model-quality evaluation",
        "dataset": "datasets/synthetic/classification_quality_eval.jsonl",
        "dataset_provenance": "synthetic; manually authored labels; not representative user traffic",
        "model_name": model_name,
        "request_parameters": {
            "max_output_tokens": max_output_tokens,
            "temperature": 0.0,
            "top_p": 1.0,
            "concurrency": 1,
        },
        "request_failure_count": failures,
        "metrics": metrics,
        "privacy": "Prompts and model outputs are not written to experiment reports.",
        "limits": [
            "Small synthetic dataset; accuracy is not a real-world quality estimate.",
            "A single deterministic decoding configuration; no human review or safety evaluation.",
            "Exact-label parsing treats explanations with multiple labels as invalid.",
        ],
    }


def write_markdown(path: Path, result: dict[str, object]) -> None:
    metrics = result["metrics"]
    lines = [
        "# Synthetic Model Quality Baseline",
        "",
        f"- Model: `{result['model_name']}`",
        f"- Dataset: `{result['dataset']}` ({metrics['sample_count']} synthetic labeled examples)",
        f"- Accuracy: {metrics['accuracy']:.3f} ({metrics['correct_count']}/{metrics['sample_count']})",
        f"- Macro F1: {metrics['macro_f1']:.3f}",
        f"- Invalid labels: {metrics['invalid_prediction_count']}; request failures: {result['request_failure_count']}",
        "",
        "## Per-class accuracy",
        "",
        "| Class | Accuracy |",
        "|---|---:|",
    ]
    lines.extend(
        f"| {label} | {score:.3f} |"
        for label, score in metrics["per_class_accuracy"].items()
    )
    lines.extend(["", "## Confusion matrix", "", "Rows are expected labels; columns are parsed predictions.", ""])
    columns = (*metrics["labels"], "invalid")
    lines.append("| Expected \\ Predicted | " + " | ".join(columns) + " |")
    lines.append("|---|" + "---:|" * len(columns))
    for label in metrics["labels"]:
        counts = metrics["confusion_matrix"][label]
        lines.append("| " + label + " | " + " | ".join(str(counts[key]) for key in columns) + " |")
    lines.extend(["", "## Limits", "", *[f"- {item}" for item in result["limits"]], ""])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--model-name", default="mlx-community/Qwen2.5-0.5B-Instruct-4bit")
    parser.add_argument("--max-output-tokens", type=int, default=12)
    parser.add_argument("--json-output", type=Path, default=DEFAULT_JSON)
    parser.add_argument("--markdown-output", type=Path, default=DEFAULT_MARKDOWN)
    args = parser.parse_args()
    if args.max_output_tokens < 1:
        parser.error("--max-output-tokens must be positive")
    result = asyncio.run(
        evaluate(args.base_url, load_examples(args.dataset), model_name=args.model_name,
                 max_output_tokens=args.max_output_tokens)
    )
    args.json_output.parent.mkdir(parents=True, exist_ok=True)
    args.json_output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    write_markdown(args.markdown_output, result)
    print(json.dumps({"metrics": result["metrics"], "request_failures": result["request_failure_count"]}, indent=2))


if __name__ == "__main__":
    main()
