import pytest

from yieldops.forecasting.regression import ridge_forecast


def test_ridge_forecast_is_recursive_and_nonnegative():
    history = [10.0, 20.0] * 20
    predictions = ridge_forecast(history, period=2, horizon=4, penalty=0.01)
    assert len(predictions) == 4
    assert predictions == pytest.approx([10, 20, 10, 20], abs=0.2)
    assert history == [10.0, 20.0] * 20


def test_ridge_rejects_insufficient_history():
    with pytest.raises(ValueError):
        ridge_forecast([1, 2], period=24, horizon=1)
