"""Collect paired model outcomes from an explicitly selected inference API."""

import argparse
import asyncio
import json
import os
from contextlib import AsyncExitStack
from pathlib import Path

import httpx

from scripts.evaluate_model_quality import load_examples
from yieldops.evaluation.paired_routing import collect_paired_outcomes
from yieldops.optimizer.routing import RoutingStudy


async def collect(args) -> dict:
    examples = load_examples(args.dataset)
    difficulty = json.loads(args.difficulty.read_text())
    settings = json.loads(args.settings.read_text())
    models = (settings["cheap_model"], settings["strong_model"])
    # Validate rates and constraints before sending inference requests.
    probe = settings | {
        "provenance": "measured",
        "tasks": [
            {
                "task_id": "validation",
                "difficulty": 0,
                "outcomes": {
                    model: {
                        "input_tokens": 0,
                        "output_tokens": 0,
                        "correct": False,
                        "latency_ms": 1,
                    }
                    for model in models
                },
            }
        ],
    }
    RoutingStudy.model_validate(probe)
    token = os.environ.get("YIELDOPS_CLIENT_API_KEY", "")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    async with AsyncExitStack() as stack:
        urls = (
            (args.cheap_base_url, args.strong_base_url)
            if args.cheap_base_url and args.strong_base_url
            else (args.base_url, args.base_url)
        )
        clients = {}
        for model, url in zip(models, urls, strict=True):
            clients[model] = await stack.enter_async_context(
                httpx.AsyncClient(
                    base_url=url,
                    headers=headers,
                    timeout=60,
                    trust_env=False,
                    follow_redirects=False,
                )
            )
        tasks = await collect_paired_outcomes(
            clients[models[0]], examples, difficulty, models, model_clients=clients
        )
    study = RoutingStudy.model_validate(
        settings | {"provenance": "measured", "tasks": tasks}
    )
    return study.model_dump(mode="json")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", help="Shared YieldOps API URL")
    parser.add_argument("--cheap-base-url", help="YieldOps API URL for the cheap model")
    parser.add_argument(
        "--strong-base-url", help="YieldOps API URL for the strong model"
    )
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument(
        "--difficulty",
        type=Path,
        required=True,
        help="Task ID to precomputed difficulty",
    )
    parser.add_argument(
        "--settings",
        type=Path,
        required=True,
        help="RoutingStudy settings without tasks",
    )
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if bool(args.base_url) == bool(args.cheap_base_url or args.strong_base_url) or (
        bool(args.cheap_base_url) != bool(args.strong_base_url)
    ):
        parser.error("provide --base-url or both model-specific base URLs")
    if args.output.exists():
        parser.error("output already exists")
    result = asyncio.run(collect(args))
    with args.output.open("x") as output:
        output.write(json.dumps(result, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
