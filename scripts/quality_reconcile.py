"""Read the private ledger without contacting any provider."""

import json
import sqlite3

from scripts.quality_live import STATE
from yieldops.evaluation.quality_live import CAP, EXPERIMENT, MAX_REQUESTS


def main() -> None:
    path = STATE / "ledger.sqlite"
    if not path.exists():
        print(
            json.dumps(
                {"status": "no live ledger", "requests": 0, "estimated_cost_usd": 0}
            )
        )
        return
    with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as db:
        rows = db.execute(
            "SELECT status, reserved, result, item FROM attempts WHERE experiment=?",
            (EXPERIMENT,),
        ).fetchall()
    known = []
    unknown = 0
    for status, reserved, result, _ in rows:
        if status == "complete" and result:
            known.append(json.loads(result)["outcome"]["cloud_cost_usd"])
        else:
            unknown += 1
    print(
        json.dumps(
            {
                "experiment_id": EXPERIMENT,
                "reserved_attempts": len(rows),
                "completed": len(known),
                "uncertain_or_incomplete": unknown,
                "development_attempts": sum(
                    item.startswith("development:") for *_, item in rows
                ),
                "heldout_attempts": sum(
                    item.startswith("heldout:") for *_, item in rows
                ),
                "estimated_known_cost_usd": sum(known),
                "reserved_upper_estimate_usd": sum(r[1] for r in rows),
                "cap_usd": CAP,
                "max_requests": MAX_REQUESTS,
                "note": "Incomplete requests retain their full reservation; reconcile with provider billing.",
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
