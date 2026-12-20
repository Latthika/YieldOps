from scripts.build_portfolio_report import build_report


def test_portfolio_report_uses_saved_evidence_and_limits():
    report = build_report()
    assert "Inference serving tradeoffs" in report
    assert "11.160 req/s" in report
    assert "551.81 ms" in report
    assert "not CUDA or production capacity evidence" in report
