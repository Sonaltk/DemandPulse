import lightgbm as lgb
import pandas as pd

f = pd.read_parquet("data/features/features.parquet")

# Everything except identifiers and current-week values (those would leak the answer)
EXCLUDE = ("stock_code", "week_start", "units", "revenue", "orders", "avg_price")
FEATURES = [c for c in f.columns if c not in EXCLUDE]

params = dict(
    objective="tweedie", tweedie_variance_power=1.3,
    n_estimators=500, learning_rate=0.05, num_leaves=31,
    min_child_samples=50, subsample=0.8, subsample_freq=1,
    colsample_bytree=0.8, random_state=42, verbose=-1,
)


def wape(y, p):
    return (y - p).abs().sum() / y.sum()


def bias(y, p):
    return (p - y).sum() / y.sum()


rows = []
for start in ["2011-01-03", "2011-04-04", "2011-07-04", "2011-10-03"]:
    start = pd.Timestamp(start)
    end = start + pd.Timedelta(weeks=9)

    train = f[f["week_start"] < start]
    test = f[(f["week_start"] >= start) & (f["week_start"] < end)]
    test = test.dropna(subset=["roll_mean_8"])
    y = test["units"]

    model = lgb.LGBMRegressor(**params).fit(train[FEATURES], train["units"])
    pred = model.predict(test[FEATURES]).clip(min=0)
    blend = (pred + test["roll_mean_8"]) / 2

    print(f"{start.date()}: train {len(train):,} rows, test {len(test):,} rows")
    rows.append({
        "window": str(start.date()),
        "avg8 WAPE": wape(y, test["roll_mean_8"]),
        "avg4 WAPE": wape(y, test["roll_mean_4"]),
        "model WAPE": wape(y, pred),
        "blend WAPE": wape(y, blend),
        "avg8 bias": bias(y, test["roll_mean_8"]),
        "model bias": bias(y, pred),
    })

res = pd.DataFrame(rows).set_index("window")
res.loc["average"] = res.mean()
print("\nAll values in %:")
print((res * 100).round(1).to_string())