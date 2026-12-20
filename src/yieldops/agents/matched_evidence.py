"""Convert matched benchmark reports into explicitly labeled agent evidence."""

from yieldops.optimizer.matched_sweep import MatchedReport

from .schemas import CandidateEvidence, QualityDatasetProvenance


def candidate_from_matched_payload(
    payload: dict, *, candidate_id: str
) -> CandidateEvidence:
    """Preserve measured performance and synthetic or representative labels."""
    from statistics import median

    report = MatchedReport.model_validate(payload)
    if (
        payload.get("performance_provenance") != "measured"
        or payload.get("quality_metric_provenance") != "measured"
    ):
        raise ValueError("measured performance and quality provenance are required")
    if not report.model_revision or report.dataset_provenance == "unknown":
        raise ValueError("model revision and dataset provenance are required")
    concurrency = report.configuration.get("concurrency")
    if concurrency is None or concurrency < 1 or int(concurrency) != concurrency:
        raise ValueError("a positive integer concurrency is required")
    if report.configuration.get("repetitions", len(report.trials)) != len(
        report.trials
    ):
        raise ValueError("repetition count does not match")
    total = sum(t.requests for t in report.trials)
    successful = sum(t.successful for t in report.trials)
    if not successful or any(
        t.successful > t.requests
        or t.quality.sample_count != t.requests
        or t.quality.correct_count > t.successful
        for t in report.trials
    ):
        raise ValueError("inconsistent trial counts")
    f1 = [trial["quality"]["macro_f1"] for trial in payload["trials"]]
    return CandidateEvidence(
        candidate_id=candidate_id,
        model_name=report.model,
        concurrency=int(concurrency),
        p95_latency_ms=median(t.client_p95_ms for t in report.trials),
        p95_latency_provenance="measured",
        throughput_requests_per_second=median(
            t.requests_per_second for t in report.trials
        ),
        throughput_provenance="measured",
        success_rate=successful / total,
        reliability_provenance="measured",
        quality_accuracy=sum(t.quality.correct_count for t in report.trials) / total,
        quality_macro_f1=median(f1),
        quality_sample_count=report.trials[0].quality.sample_count,
        quality_dataset_id=report.dataset,
        quality_dataset_provenance=QualityDatasetProvenance(report.dataset_provenance),
        quality_metric_provenance="measured",
    )
