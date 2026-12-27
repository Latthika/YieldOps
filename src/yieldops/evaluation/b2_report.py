"""Reconcile B2 operational records and score the fixed comparisons."""

from collections import defaultdict
from statistics import mean

from yieldops.evaluation.b1_campaign import partition_fingerprint, verified_manifest
from yieldops.evaluation.b1_classical import row_id
from yieldops.evaluation.b2_classical import frozen_conditions, predictions
from yieldops.evaluation.b2_protocol import reconstruct_cloud
from yieldops.evaluation.b2_statistics import evaluate
from yieldops.evaluation.classification import classification_metrics


def build_report(protocol, plan, ledger, population, training):
    m = verified_manifest(protocol)
    final = verified_manifest(plan)
    truth = {row_id(r): r["category"] for r in population}
    if (
        final["protocol_fingerprint"] != protocol["fingerprint"]
        or partition_fingerprint(population) != final["population_fingerprint"]
        or partition_fingerprint(training) != m["partitions"]["train"]
        or frozen_conditions(training) != m["expanded_classical_conditions"]
        or str(ledger.resolve()) != m["execution"]["ledger"]
    ):
        raise ValueError("report inputs do not match the frozen evaluation")
    cloud = reconstruct_cloud(plan, ledger)
    if set(truth) != set(cloud):
        raise ValueError("planned and report populations differ")
    models = {}
    classical_predictions = {}
    groups = defaultdict(list)
    for name, run in predictions(training, population):
        predicted = run.pop("predictions")
        if predicted.keys() != truth.keys():
            raise ValueError(
                "classical prediction IDs differ from the planned population"
            )
        classical_predictions[name] = predicted
        metrics = classification_metrics(
            truth.values(), [predicted[key] for key in truth], labels=m["labels"]
        )
        models[name] = run | {
            k: metrics[k] for k in ("accuracy", "macro_f1", "sample_count")
        }
        groups[(run["cap"], run["min_df"])].append(models[name])
        if name == m["primary"][0]:
            primary = evaluate(
                truth,
                {
                    key: {"status": "valid", "label": label}
                    for key, label in predicted.items()
                },
                cloud,
                m["labels"],
            )
    summaries = {}
    meets = {}
    for (cap, df), runs in groups.items():
        key = f"{cap}-df{df}"
        summaries[key] = {
            metric: {"mean": mean(values), "min": min(values), "max": max(values)}
            for metric in ("accuracy", "macro_f1", "training_count")
            for values in [[r[metric] for r in runs]]
        }
        meets[key] = all(
            run["accuracy"] >= primary["claude"]["accuracy"]
            and run["macro_f1"] >= primary["claude"]["macro_f1"]
            for run in runs
        )
    order = [1, 5, 10, 20, 40, 70, "all"]
    smallest = (
        {
            str(df): next((cap for cap in order if meets[f"{cap}-df{df}"]), None)
            for df in (1, 2)
        }
        if primary["evidence"] == "complete"
        else None
    )
    usage = {
        key: sum(record.get(key, 0) for record in cloud.values())
        for key in ("input_tokens", "output_tokens", "estimated_cost_usd")
    }
    return {
        "cloud_usage": usage,
        "plan_fingerprint": plan["fingerprint"],
        "primary": primary,
        "learning_curve": models,
        "curve_summary": summaries,
        "smallest_tested_cap_all_seeds_meet_both_metrics": smallest,
        "cloud_operational_records": cloud,
        "classical_prediction_records": {
            "truth": truth,
            "configurations": classical_predictions,
        },
    }
