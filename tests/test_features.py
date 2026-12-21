import numpy as np
import pandas as pd
import pytest

from src.training.features import add_forecast_week, build_features, select_skus
from src.training.forecaster import EXCLUDE
from tests.helpers import make_weekly


def feature_columns(df):
    return [c for c in df.columns if c not in EXCLUDE]


def test_lags_use_only_the_past():
    w = make_weekly(n_weeks=60, n_skus=1)
    feats = build_features(w).reset_index(drop=True)
    units = w["units"].to_numpy()
    for i in (0, 10, 30, 58):
        t = i + 1  # the first week of each SKU is dropped, so row i is week i+1
        assert feats.loc[i, "lag_1"] == units[t - 1]
        if t >= 4:
            assert feats.loc[i, "lag_4"] == units[t - 4]


def test_rolling_means_exclude_the_current_week():
    w = make_weekly(n_weeks=40, n_skus=1)
    feats = build_features(w).reset_index(drop=True)
    units = w["units"].to_numpy()
    t = 20
    assert feats.loc[t - 1, "roll_mean_4"] == pytest.approx(units[t - 4:t].mean())
    assert feats.loc[t - 1, "roll_mean_8"] == pytest.approx(units[t - 8:t].mean())


def test_changing_the_current_week_does_not_change_its_features():
    """If this fails, the model can see the answer it is trying to predict."""
    w = make_weekly(n_weeks=60, n_skus=4)
    changed = w.copy()
    last = changed["week_start"].max()
    mask = changed["week_start"] == last
    changed.loc[mask, ["units", "revenue", "orders"]] *= 100

    a, b = build_features(w), build_features(changed)
    cols = ["stock_code"] + feature_columns(a)
    pd.testing.assert_frame_equal(
        a[a["week_start"] == last][cols].reset_index(drop=True),
        b[b["week_start"] == last][cols].reset_index(drop=True),
    )


def test_add_forecast_week_appends_one_empty_row_per_sku():
    w = make_weekly(n_weeks=10, n_skus=3)
    out = add_forecast_week(w)
    new = out[out["units"].isna()]
    assert len(out) == len(w) + 3
    assert set(new["stock_code"]) == set(w["stock_code"])
    assert (new["week_start"] == w["week_start"].max() + pd.Timedelta(weeks=1)).all()


def test_forecast_row_features_come_from_history():
    w = make_weekly(n_weeks=60, n_skus=3)
    feats = build_features(add_forecast_week(w))
    future = feats[feats["units"].isna()].set_index("stock_code")
    assert len(future) == 3
    for sku, grp in w.groupby("stock_code"):
        assert future.loc[sku, "lag_1"] == grp.sort_values("week_start")["units"].iloc[-1]


def test_select_skus_keeps_only_long_active_series():
    weeks = pd.date_range("2010-01-04", periods=80, freq="W-MON")

    def frame(code, units, idx):
        return pd.DataFrame({"stock_code": code, "week_start": weeks[idx],
                             "units": units, "avg_price": 2.0})

    w = pd.concat([
        frame("FULL", np.full(80, 10), slice(0, 80)),                  # long and still selling
        frame("NEW", np.full(30, 10), slice(50, 80)),                  # under 52 weeks of history
        frame("DEAD", np.r_[np.full(28, 10), np.zeros(52, dtype=int)], slice(0, 80)),  # stopped selling
    ], ignore_index=True)
    assert set(select_skus(w)) == {"FULL"}