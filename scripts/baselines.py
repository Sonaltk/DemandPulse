import pandas as pd

f = pd.read_parquet("data/features/features.parquet")

TEST_START = "2011-10-03"
test = f[f["week_start"] >= TEST_START].copy()

# Same rows for every method, so the comparison is fair
test = test.dropna(subset=["lag_52"])

y = test["units"]


def wape(pred):
    return (y - pred).abs().sum() / y.sum()


def bias(pred):
    return (pred - y).sum() / y.sum()


methods = {
    "same as last week (lag_1)": test["lag_1"],
    "average of last 4 weeks": test["roll_mean_4"],
    "average of last 8 weeks": test["roll_mean_8"],
    "same week last year (lag_52)": test["lag_52"],
}

print(f"test rows: {len(test):,}   weeks: {test['week_start'].nunique()}")
print(f"train rows (before {TEST_START}): {(f['week_start'] < TEST_START).sum():,}\n")

print(f"{'method':32s}{'WAPE':>8s}{'bias':>9s}")
for name, pred in methods.items():
    print(f"{name:32s}{wape(pred):>8.1%}{bias(pred):>9.1%}")