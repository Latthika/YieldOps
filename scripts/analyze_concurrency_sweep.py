"""Produce a constrained, evidence-checked report from saved experiment JSON."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from yieldops.optimizer.concurrency import SweepConstraints, analyze_concurrency_sweep

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BENCHMARK = ROOT / "experiments/results/milestone_4_concurrency.json"
DEFAULT_QUALITY = ROOT / "experiments/results/model_quality_synthetic.json"
DEFAULT_JSON = ROOT / "experiments/results/concurrency_optimization_analysis.json"
DEFAULT_MARKDOWN = ROOT / "experiments/results/concurrency_optimization_analysis.md"


def write_markdown(path: Path, result: dict[str, Any]) -> None:
    constraints = result["constraints"]
    rows = [
        "# Constrained Concurrency Analysis",
        "",
        "This is an evidence audit of an existing measured sweep, not a production SLO decision.",
        "",
        f"Caller-supplied exploratory constraints: client P95 ≤ {constraints['max_client_p95_ms']:.2f} ms; ",
        f"accuracy ≥ {constraints['min_quality_accuracy']:.3f}; error rate ≤ {constraints['max_error_rate']:.3f}.",
        f"Synthetic quality explicitly allowed: `{constraints['allow_synthetic_quality']}`.",
        "",
        "| Candidate | Throughput req/s | Client P95 ms | Error rate | Quality evidence matches? | Feasible? |",
        "|---|---:|---:|---:|:---:|:---:|",
    ]
    for candidate in result["candidates"]:
        rows.append(
            "| {candidate_id} | {throughput:.3f} | {p95:.2f} | {error:.3f} | {quality} | {feasible} |".format(
                candidate_id=candidate["candidate_id"],
                throughput=candidate["throughput_requests_per_second"],
                p95=candidate["client_p95_latency_ms"],
                error=candidate["error_rate"],
                quality="yes" if candidate["quality_config_match"] else "no",
                feasible="yes" if candidate["feasible"] else "no",
            )
        )
    rows.extend(["", "## Performance Pareto frontier", ""])
    rows.append(", ".join(result["measured_performance_pareto_front"]) or "None")
    rows.extend(["", "## Decision", ""])
    selected = result["selected_candidate"]
    if selected:
        rows.append(
            f"Selected `{selected['candidate_id']}` under the supplied constraints."
        )
    else:
        rows.append(
            "No candidate selected. The optimizer withheld a quality-constrained recommendation."
        )
    for candidate in result["candidates"]:
        if candidate["rejection_reasons"]:
            rows.append(
                f"- `{candidate['candidate_id']}`: "
                + "; ".join(candidate["rejection_reasons"])
            )
    rows.extend(["", "## Evidence limits", ""])
    rows.extend(f"- {limit}" for limit in result["limits"])
    rows.append("")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(rows))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--benchmark", type=Path, default=DEFAULT_BENCHMARK)
    parser.add_argument("--quality", type=Path, action="append")
    parser.add_argument("--max-client-p95-ms", type=float, required=True)
    parser.add_argument("--min-quality-accuracy", type=float, required=True)
    parser.add_argument("--max-error-rate", type=float, required=True)
    parser.add_argument("--allow-synthetic-quality", action="store_true")
    parser.add_argument("--json-output", type=Path, default=DEFAULT_JSON)
    parser.add_argument("--markdown-output", type=Path, default=DEFAULT_MARKDOWN)
    args = parser.parse_args()
    try:
        constraints = SweepConstraints(
            max_client_p95_ms=args.max_client_p95_ms,
            min_quality_accuracy=args.min_quality_accuracy,
            max_error_rate=args.max_error_rate,
            allow_synthetic_quality=args.allow_synthetic_quality,
        )
        reports = [
            json.loads(path.read_text()) for path in (args.quality or [DEFAULT_QUALITY])
        ]
        result = analyze_concurrency_sweep(
            json.loads(args.benchmark.read_text()),
            reports,
            constraints,
        )
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        parser.error(str(exc))
    args.json_output.parent.mkdir(parents=True, exist_ok=True)
    args.json_output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    write_markdown(args.markdown_output, result)
    print(
        json.dumps(
            {
                "recommendation_status": result["recommendation_status"],
                "measured_performance_pareto_front": result[
                    "measured_performance_pareto_front"
                ],
                "selected_candidate": result["selected_candidate"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
