"""Explicitly authorized, resumable Anthropic study. See docs/V03_LIVE_RUN.md."""

import argparse
import json
import os
import tempfile
from pathlib import Path

from yieldops.common.schemas import InferenceRequest
from yieldops.evaluation.banking77 import digest, normalize, protocol
from yieldops.evaluation.experiment_ledger import ExperimentLedger
from yieldops.evaluation.quality_live import (
    CAP,
    EXPERIMENT,
    MAX_REQUESTS,
    MODEL,
    RESERVATION,
    prepare,
)
from yieldops.evaluation.quality_prompt import (
    MAX_OUTPUT_TOKENS,
    classification_prompt,
    parse_classification,
)
from yieldops.evaluation.quality_routing import select_threshold
from yieldops.inference.anthropic import AnthropicBackend
from yieldops.inference.errors import InferenceBackendError

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / ".cache/quality-v03-live"


def write_new(path: Path, value: dict) -> None:
    """Never replace a frozen record."""
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        try:
            json.dump(value, handle, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        except BaseException:
            temp.unlink(missing_ok=True)
            raise
    try:
        os.link(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def fingerprint() -> str:
    files = [
        "experiments/quality_v03/protocol.json",
        "src/yieldops/evaluation/quality_prompt.py",
        "src/yieldops/evaluation/banking77.py",
        "src/yieldops/evaluation/quality_live.py",
        "src/yieldops/evaluation/quality_routing.py",
        "scripts/quality_live.py",
        "src/yieldops/evaluation/quality_statistics.py",
        "scripts/quality_live_analysis.py",
        "src/yieldops/evaluation/experiment_ledger.py",
        "src/yieldops/evaluation/quality_experiment.py",
        "src/yieldops/inference/anthropic.py",
        "src/yieldops/optimizer/routing.py",
        "scripts/quality_live_report.py",
        "scripts/quality_heldout_local.py",
        "src/yieldops/evaluation/quality_report.py",
        "src/yieldops/common/schemas.py",
        "scripts/run_quality_study.py",
        "scripts/run_quality_local.py",
        "src/yieldops/inference/openai_compatible.py",
        "experiments/quality_v03/results/dev_qwen05b.json",
        "uv.lock",
    ]
    return digest(
        b"".join(name.encode() + b"\0" + (ROOT / name).read_bytes() for name in files)
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "stage", choices=["preflight", "development", "freeze", "heldout"]
    )
    parser.add_argument("--approve-paid-study", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    config = protocol()
    samples, _, labels, audit = prepare(config, ROOT / ".cache/banking77")
    audit.update(
        protocol_fingerprint=fingerprint(),
        model=MODEL,
        max_requests=MAX_REQUESTS,
        cap_usd=CAP,
        retries=0,
        max_output_tokens=MAX_OUTPUT_TOKENS,
    )
    if args.stage == "preflight":
        print(json.dumps(audit, indent=2))
        return
    if args.stage in ("development", "heldout") and (
        not args.approve_paid_study or not os.environ.get("ANTHROPIC_API_KEY")
    ):
        raise SystemExit(
            "Paid-study approval and ANTHROPIC_API_KEY required. No API request sent."
        )
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    manifest = STATE / "manifest.json"
    if (
        manifest.exists()
        and args.stage in ("development", "heldout")
        and not (STATE / "ledger.sqlite").exists()
    ):
        raise SystemExit(
            "Existing study manifest has no ledger. Manual review required; no requests sent."
        )
    if not manifest.exists():
        if args.stage != "development" or not args.approve_paid_study:
            raise SystemExit(
                "Start with approved development after reviewing preflight."
            )
        write_new(manifest, audit)
    if json.loads(manifest.read_text()) != audit:
        raise SystemExit("Study fingerprint changed. Stop for review.")
    freeze = STATE / "policy.json"
    if args.stage == "freeze":
        from scripts.quality_live_analysis import classical_predictions
        from yieldops.evaluation.quality_live import paired

        cloud = json.loads((STATE / "development.json").read_text())
        classical = classical_predictions(
            config, samples, ROOT / ".cache/banking77", "development"
        )
        pairs = paired(samples["development"], classical, cloud["outcomes"])
        r = config["routing"]
        selection = select_threshold(
            pairs,
            labels,
            r["thresholds"],
            min_accuracy=r["min_accuracy"],
            max_accuracy_loss=r["max_accuracy_loss_vs_cloud"],
            max_failure_rate=r["max_failure_rate"],
            max_p95_ms=r["max_p95_latency_ms"],
        )
        write_new(
            freeze,
            {
                "fingerprint": audit["protocol_fingerprint"],
                "development_sha256": digest((STATE / "development.json").read_bytes()),
                "classical": classical,
                "selected_threshold": selection["selected_threshold"]
                if selection["selected_threshold"] is not None
                else 1.0,
                "development_feasible": selection["selected_threshold"] is not None,
                "selection_rule": "best feasible; otherwise fixed threshold 1.0 for diagnostic replay only",
            },
        )
        print("Policy frozen:", selection["selected_threshold"])
        return
    if not args.approve_paid_study:
        raise SystemExit("Explicit paid-study flag required.")
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise SystemExit("ANTHROPIC_API_KEY is unavailable. No API request sent.")
    if args.stage == "heldout" and not freeze.exists():
        raise SystemExit("Freeze the development policy first.")
    if args.stage == "heldout":
        policy = json.loads(freeze.read_text())
        if policy["fingerprint"] != audit["protocol_fingerprint"] or policy[
            "development_sha256"
        ] != digest((STATE / "development.json").read_bytes()):
            raise SystemExit(
                "Frozen policy or development evidence changed. No requests sent."
            )
    if args.stage == "development" and freeze.exists():
        raise SystemExit("Development is frozen.")
    ledger = ExperimentLedger(STATE / "ledger.sqlite")
    backend = AnthropicBackend(key, MODEL, CAP, timeout_seconds=30, max_retries=0)
    outcomes = {}
    result_path = STATE / f"{args.stage}.json"
    if result_path.exists():
        print(f"{args.stage}: already complete; no requests sent")
        ledger.close()
        backend.close()
        return
    try:
        for row in samples[args.stage]:
            item = args.stage + ":" + digest(normalize(row["text"]).encode())
            prompt = classification_prompt(row["text"], labels)
            request = InferenceRequest(
                experiment_id=EXPERIMENT,
                model_name=MODEL,
                prompt=prompt,
                task_category="classification",
                max_output_tokens=MAX_OUTPUT_TOKENS,
                temperature=0,
                top_p=1,
                stream=True,
            )

            def call() -> dict:
                try:
                    response = backend.infer(request)
                except InferenceBackendError as exc:
                    # Retain sanitized evidence while the reservation remains uncertain.
                    failure_path = STATE / (
                        "failure-" + args.stage + "-" + item.split(":")[1] + ".json"
                    )
                    if not failure_path.exists():
                        write_new(failure_path, exc.telemetry.model_dump(mode="json"))
                    raise
                t = response.telemetry
                if (
                    not t.success
                    or t.provenance != "measured"
                    or t.token_count_provenance != "measured"
                    or t.estimated_cost_usd is None
                    or t.end_to_end_latency_ms is None
                    or t.experiment_id != EXPERIMENT
                    or t.model_name != MODEL
                    or t.estimated_cost_usd > RESERVATION
                ):
                    raise ValueError("unverified provider evidence")
                return {
                    "outcome": {
                        "label": parse_classification(response.output, labels),
                        "latency_ms": t.end_to_end_latency_ms,
                        "cloud_cost_usd": t.estimated_cost_usd,
                        "failed": False,
                        "input_tokens": t.input_tokens,
                        "output_tokens": t.output_tokens,
                        "ttft_ms": t.ttft_ms,
                        "output_tokens_per_second": t.output_tokens_per_second,
                    },
                    "request_id": str(t.request_id),
                    "telemetry": t.model_dump(mode="json"),
                }

            try:
                result = ledger.run_once(
                    EXPERIMENT, item, MODEL, RESERVATION, CAP, MAX_REQUESTS, call
                )
            except InferenceBackendError as exc:
                print("Stopped on provider error:", exc.telemetry.error_type)
                raise SystemExit(
                    "Reservation retained; manual review required."
                ) from None
            outcomes[item.split(":", 1)[1]] = result["outcome"]
        write_new(STATE / f"{args.stage}.json", {"outcomes": outcomes})
        print(f"{args.stage}: {len(outcomes)} completed, ledger retained in {STATE}")
    finally:
        ledger.close()
        backend.close()


if __name__ == "__main__":
    main()
