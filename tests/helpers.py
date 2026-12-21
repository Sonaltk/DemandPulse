import numpy as np
import pandas as pd


def make_weekly(n_weeks=60, n_skus=3, seed=0, mean=20.0):
    """Synthetic weekly demand in the same shape the pipeline produces."""
    rng = np.random.default_rng(seed)
    weeks = pd.date_range("2010-01-04", periods=n_weeks, freq="W-MON")
    frames = []
    for i in range(n_skus):
        units = rng.poisson(mean, n_weeks)
        frames.append(pd.DataFrame({
            "stock_code": f"SKU{i}",
            "week_start": weeks,
            "units": units,
            "revenue": units * 2.0,
            "orders": np.maximum(units // 5, 1),
            "avg_price": 2.0,
        }))
    return pd.concat(frames, ignore_index=True)