import lightgbm as lgb
import numpy as np
import pandas as pd

f = pd.read_parquet("data/features/features.parquet")

TEST_START = "2011-10-03"
FEATURES = [
    "lag_1", "lag_2", "lag_4", "lag_8", "lag_52",
    "roll_mean_4", "roll_mean_8", "roll_std_4",
    "price_lag_1", "week_of_year", "month",
    "roll_mean_26", "trend_4_vs_26", "active_rate_8",
    "sku_age_weeks", "market_momentum",
]

train = f[f["week_start"] < TEST_START]
test = f[f["week_start"] >= TEST_START].dropna(subset=["lag_52"])  # same rows as the baselines
y = test["units"]


def wape(pred):
    return (y - pred).abs().sum() / y.sum()


def bias(pred):
    return (pred - y).sum() / y.sum()


params = dict(
    n_estimators=500, learning_rate=0.05, num_leaves=31,
    min_child_samples=50, subsample=0.8, subsample_freq=1,
    colsample_bytree=0.8, random_state=42, verbose=-1,
)

# Model A: learns log(1 + units), prediction converted back
model_a = lgb.LGBMRegressor(**params)
model_a.fit(train[FEATURES], np.log1p(train["units"]))
pred_a = np.expm1(model_a.predict(test[FEATURES])).clip(min=0)

# Model B: learns raw units with a loss made for spiky counts
model_b = lgb.LGBMRegressor(objective="tweedie", tweedie_variance_power=1.3, **params)
model_b.fit(train[FEATURES], train["units"])
pred_b = model_b.predict(test[FEATURES]).clip(min=0)

print(f"{'method':32s}{'WAPE':>8s}{'bias':>9s}")
print(f"{'baseline: last 8 weeks avg':32s}{wape(test['roll_mean_8']):>8.1%}{bias(test['roll_mean_8']):>9.1%}")
print(f"{'LightGBM A (log1p)':32s}{wape(pred_a):>8.1%}{bias(pred_a):>9.1%}")
print(f"{'LightGBM B (tweedie)':32s}{wape(pred_b):>8.1%}{bias(pred_b):>9.1%}")

gain = pd.Series(
    model_b.booster_.feature_importance("gain"), index=FEATURES
).sort_values(ascending=False)
print("\nFeature importance (model B, share of total gain):")
print((gain / gain.sum()).round(3))