"""Export a sanitized, aggregate study review without provider access."""

import json
import sqlite3

from scripts.quality_live import ROOT, STATE, fingerprint


def main() -> None:
    manifest = json.loads((STATE / "manifest.json").read_text())
    policy = json.loads((STATE / "policy.json").read_text())
    if (
        manifest["protocol_fingerprint"] != fingerprint()
        or policy["fingerprint"] != fingerprint()
    ):
        raise SystemExit("Study fingerprint mismatch.")
    report = json.loads((STATE / "report.json").read_text())
    public = {
        "experiment_id": manifest["experiment_id"]
        if "experiment_id" in manifest
        else "yieldops-v03-banking77-live-v1",
        "protocol_fingerprint": fingerprint(),
        "sample_fingerprints": manifest["sample_fingerprints"],
        "selected_threshold": policy["selected_threshold"],
        "development_feasible": policy["development_feasible"],
        "interpretation": "Threshold zero accepts all valid classical predictions; no observed fallback. Routing is offline replay.",
        "splits": {},
    }
    for split, result in report.items():
        public["splits"][split] = {
            key: result[key]
            for key in (
                "metrics",
                "fallback_rate",
                "confidence_calibration",
                "bootstrap",
                "optimizer",
                "adaptive_recommendation",
                "routing_provenance",
                "local_hardware_energy_cost",
            )
        }
        # Labels and hashed IDs illustrate errors without disclosing request text.
        public["splits"][split]["representative_disagreements"] = result[
            "disagreements"
        ][:12]
        public["splits"][split]["disagreement_count"] = len(result["disagreements"])
    with sqlite3.connect(f"file:{STATE / 'ledger.sqlite'}?mode=ro", uri=True) as db:
        rows = db.execute(
            "SELECT status, reserved, result, item FROM attempts"
        ).fetchall()
    if len(rows) != 154 or any(status != "complete" for status, *_ in rows):
        raise SystemExit("Incomplete ledger. Review privately.")
    telemetry = [json.loads(row[2])["telemetry"] for row in rows]
    public["spending"] = {
        "requests": len(rows),
        "completed": len(telemetry),
        "retries": 0,
        "development": sum(row[3].startswith("development:") for row in rows),
        "heldout": sum(row[3].startswith("heldout:") for row in rows),
        "input_tokens": sum(t["input_tokens"] for t in telemetry),
        "output_tokens": sum(t["output_tokens"] for t in telemetry),
        "estimated_cost_usd": round(sum(t["estimated_cost_usd"] for t in telemetry), 9),
        "reserved_upper_estimate_usd": round(sum(row[1] for row in rows), 9),
        "cap_usd": 0.82,
        "pricing_source": "https://platform.claude.com/docs/en/models/haiku-4-5/overview",
        "billing_verified": False,
    }
    out = ROOT / "experiments/quality_v03/results/live_review_v1.json"
    if out.exists():
        if json.loads(out.read_text()) != public:
            raise SystemExit("Existing review differs; preserve it for manual review.")
    else:
        out.write_text(json.dumps(public, indent=2) + "\n")
    print(out)


if __name__ == "__main__":
    main()
