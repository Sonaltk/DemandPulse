import numpy as np
import pandas as pd
import pytest

from src.monitoring.drift import compute_drift, psi, status_for
from tests.helpers import make_weekly

rng = np.random.default_rng(1)


def test_psi_is_near_zero_for_the_same_distribution():
    a, b = pd.Series(rng.normal(size=5000)), pd.Series(rng.normal(size=5000))
    assert psi(a, b) < 0.05


def test_psi_is_large_for_a_shifted_distribution():
    a, b = pd.Series(rng.normal(size=5000)), pd.Series(rng.normal(loc=2, size=5000))
    assert psi(a, b) > 0.2


def test_psi_of_a_constant_feature_is_zero():
    assert psi(pd.Series(np.ones(100)), pd.Series(np.ones(100))) == 0.0


@pytest.mark.parametrize("score,expected", [
    (0.0, "ok"), (0.1, "ok"), (0.15, "warn"), (0.2, "warn"), (0.25, "drift"),
])
def test_status_thresholds(score, expected):
    assert status_for(score) == expected


def test_compute_drift_returns_one_row_per_feature():
    out = compute_drift(make_weekly(n_weeks=80, n_skus=40))
    assert {"feature", "psi", "ks_stat", "status", "data_through"} <= set(out.columns)
    assert len(out) == 6
    assert (out["n_current"] == 4 * 40).all() or out["n_current"].min() > 0


def test_compute_drift_flags_a_demand_jump():
    w = make_weekly(n_weeks=80, n_skus=40)
    last4 = w["week_start"] >= w["week_start"].max() - pd.Timedelta(weeks=3)
    w.loc[last4, "units"] = w.loc[last4, "units"] * 5
    out = compute_drift(w).set_index("feature")
    assert out.loc["units", "status"] == "drift"