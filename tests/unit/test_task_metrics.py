import pytest

from yieldops.evaluation.task_metrics import (
    extraction_metrics,
    fenced_extraction_metrics,
    question_answer_metrics,
    summarization_metrics,
)


def test_fenced_extraction_is_separate_from_strict_json():
    output = '```json\n{"count": 2}\n```'
    assert extraction_metrics({"count": 2}, output)["exact_fields"] == 0
    assert fenced_extraction_metrics({"count": 2}, output)["exact_fields"] == 1
    assert (
        fenced_extraction_metrics({"count": 2}, output + " explanation")["exact_fields"]
        == 0
    )
    assert extraction_metrics({"count": 1}, '{"count":true}')["exact_fields"] == 0


def test_extraction_penalizes_extra_and_wrong_fields():
    result = extraction_metrics(
        {"item": "pen", "count": 2}, '{"item":"pen","count":3,"extra":1}'
    )
    assert result["field_precision"] == pytest.approx(1 / 3)
    assert result["field_recall"] == 0.5
    assert result["field_f1"] == pytest.approx(0.4)
    assert result["exact_fields"] == 0


@pytest.mark.parametrize("output", ["not json", "[]", "null"])
def test_extraction_rejects_non_objects(output):
    assert extraction_metrics({"count": 2}, output)["json_object_valid"] == 0


def test_question_answer_normalization_and_multiset_f1():
    assert question_answer_metrics("The blue sky", "blue sky!")["exact_match"] == 1
    assert question_answer_metrics("red red blue", "red blue")["token_f1"] == 0.8


def test_summary_lcs_preserves_order():
    result = summarization_metrics("one two three", "three two one")
    assert result["token_f1"] == 1
    assert result["lcs_f1"] == pytest.approx(1 / 3)
    assert summarization_metrics("", "")["lcs_f1"] == 1
