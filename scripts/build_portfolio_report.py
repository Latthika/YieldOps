"""Build a static, local portfolio demo from saved benchmark evidence."""

import argparse
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def build_report() -> str:
    study = json.loads(
        (ROOT / "experiments/results/milestone_4_concurrency.json").read_text()
    )
    quality = json.loads(
        (ROOT / "experiments/results/model_quality_synthetic.json").read_text()
    )
    rows = study["summary"]
    maximum = max(row["median_requests_per_second"] for row in rows)
    bars = []
    for row in rows:
        rate = row["median_requests_per_second"]
        concurrency = row["concurrency_limit"]
        p95 = row["median_client_p95_ms"]
        bars.append(
            f'<div class="row"><span>Concurrency {concurrency}</span>'
            f'<div class="track"><div class="bar" style="width:{rate / maximum * 100:.2f}%"></div></div>'
            f"<strong>{rate:.3f} req/s</strong><small>P95 {p95:.2f} ms</small></div>"
        )
    model = html.escape(str(study["configuration"]["model_name"]))
    limits = "".join(f"<li>{html.escape(limit)}</li>" for limit in study["limits"])
    metrics = quality["metrics"]
    quality_text = (
        f"Separate synthetic classification quality: {metrics['correct_count']} of "
        f"{metrics['sample_count']} correct. This sample does not establish "
        "production quality."
    )
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>YieldOps benchmark evidence</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#101827;color:#e5edf7;font:16px system-ui,sans-serif}}
main{{max-width:1120px;margin:auto;padding:48px 32px}}h1{{font-size:42px;margin:8px 0}}h2{{margin-top:0}}
.tag,small{{color:#a5b8ce}}.card{{background:#1a2638;border:1px solid #304158;border-radius:14px;padding:24px;margin-top:22px}}
.row{{display:grid;grid-template-columns:140px 1fr 115px 125px;align-items:center;gap:14px;margin:22px 0}}
.track{{background:#293a50;height:22px;border-radius:5px;overflow:hidden}}.bar{{background:#54c4b6;height:100%}}
li{{margin:8px 0}}code{{overflow-wrap:anywhere;color:#87dfd2}}@media(max-width:700px){{.row{{grid-template-columns:1fr 1fr}}}}
</style><main><div class="tag">YIELDOPS · LOCAL EXPERIMENT</div>
<h1>Inference serving tradeoffs</h1><p>Measured Apple Silicon study · three trials per concurrency level</p>
<section class="card"><h2>Throughput and tail latency</h2><p>Model <code>{model}</code></p>
{"".join(bars)}</section><section class="card"><h2>Interpretation</h2>
<p>Bars show median trial throughput. P95 is the median of trial client P95 values.
Higher concurrency can improve throughput while increasing tail latency.</p>
<p>{quality_text}</p><ul>{limits}</ul></section>
<p class="tag">Source · experiments/results/milestone_4_concurrency.json</p></main></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with args.output.open("x") as output:
        output.write(build_report())


if __name__ == "__main__":
    main()
