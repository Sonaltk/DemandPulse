import numpy as np
import pandas as pd
import pytest

from src.training.features import add_forecast_week, build_features
from src.training.forecaster import EXCLUDE, forecast, load, save, train
from tests.helpers import make_weekly


@pytest.fixture(scope="module")
def trained():
    w = make_weekly(n_weeks=80, n_skus=5)
    feats = build_features(add_forecast_week(w))
    model, cols = train(feats)
    return w, feats, model, cols


def test_one_non_negative_forecast_per_sku(trained):
    w, feats, model, cols = trained
    preds = forecast(feats, model, cols)
    assert len(preds) == 5
    assert set(preds["stock_code"]) == set(w["stock_code"])
    assert (preds["forecast_units"] >= 0).all()


def test_forecast_is_the_blend_of_model_and_baseline(trained):
    _, feats, model, cols = trained
    preds = forecast(feats, model, cols)
    expected = (preds["model_units"] + preds["baseline_units"]) / 2
    assert np.allclose(preds["forecast_units"], expected, atol=0.11)  # allow rounding


def test_forecast_week_is_the_week_after_the_data(trained):
    w, feats, model, cols = trained
    preds = forecast(feats, model, cols)
    assert (preds["forecast_week"] == w["week_start"].max() + pd.Timedelta(weeks=1)).all()


def test_model_never_sees_current_week_columns(trained):
    _, _, _, cols = trained
    assert not set(cols) & set(EXCLUDE)


def test_save_and_load_roundtrip(trained, tmp_path):
    w, feats, model, cols = trained
    path = str(tmp_path / "model.joblib")
    save(model, cols, w["week_start"].max().date(), path)
    model2, cols2, data_through = load(path)
    assert cols2 == cols
    assert data_through == str(w["week_start"].max().date())
    X = feats[feats["units"].isna()][cols]
    np.testing.assert_allclose(model.predict(X), model2.predict(X))