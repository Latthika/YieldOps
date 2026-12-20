import pytest

from yieldops.evaluation.classification import classification_metrics, parse_label


def test_parse_label_accepts_one_known_label_case_insensitively() -> None:
    assert parse_label("The category is BILLING.") == "billing"


@pytest.mark.parametrize(
    "output", ["", "This is billing or account_access", "technical support"]
)
def test_parse_label_rejects_missing_ambiguous_or_unrecognized_output(
    output: str,
) -> None:
    assert parse_label(output) is None


def test_classification_metrics_counts_invalid_output_as_incorrect() -> None:
    result = classification_metrics(
        ["billing", "account_access"],
        ["billing", None],
        labels=("billing", "account_access"),
    )
    assert result["accuracy"] == 0.5
    assert result["macro_f1"] == 0.5
    assert result["invalid_prediction_count"] == 1
    assert result["confusion_matrix"]["account_access"]["invalid"] == 1


def test_classification_metrics_rejects_mismatched_samples() -> None:
    with pytest.raises(ValueError, match="equal lengths"):
        classification_metrics(["billing"], [])


def test_classification_metrics_counts_unknown_prediction_as_invalid() -> None:
    result = classification_metrics(["billing"], ["unknown"])
    assert result["invalid_prediction_count"] == 1
    assert result["confusion_matrix"]["billing"]["invalid"] == 1
