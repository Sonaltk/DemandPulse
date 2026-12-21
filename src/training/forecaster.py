import joblib
import lightgbm as lgb
import pandas as pd

# Columns that describe the current week (they would leak the answer) or identify the row
EXCLUDE = ("stock_code", "week_start", "units", "revenue", "orders", "avg_price")

PARAMS = dict(
    objective="tweedie", tweedie_variance_power=1.3,
    n_estimators=500, learning_rate=0.05, num_leaves=31,
    min_child_samples=50, subsample=0.8, subsample_freq=1,
    colsample_bytree=0.8, random_state=42, verbose=-1,
    deterministic=True, force_row_wise=True,
)

def train(feats: pd.DataFrame):
    """Fit on every week where we know the real units."""
    hist = feats[feats["units"].notna()]
    cols = [c for c in hist.columns if c not in EXCLUDE]
    model = lgb.LGBMRegressor(**PARAMS).fit(hist[cols], hist["units"])
    return model, cols


def forecast(feats: pd.DataFrame, model, cols) -> pd.DataFrame:
    """Predict the future week: a 50/50 blend of the model and the 8-week average."""
    nxt = feats[feats["units"].isna()].copy()
    model_units = pd.Series(model.predict(nxt[cols]).clip(min=0), index=nxt.index)
    baseline = nxt["roll_mean_8"].fillna(model_units)  # fallback if no history
    return pd.DataFrame({
        "stock_code": nxt["stock_code"],
        "forecast_week": nxt["week_start"],
        "model_units": model_units.round(1),
        "baseline_units": baseline.round(1),
        "forecast_units": ((model_units + baseline) / 2).round(1),
    }).reset_index(drop=True)


def save(model, cols, data_through, path="models/forecaster.joblib"):
    joblib.dump({"model": model, "features": cols, "data_through": str(data_through)}, path)


def load(path="models/forecaster.joblib"):
    bundle = joblib.load(path)
    return bundle["model"], bundle["features"], bundle["data_through"]