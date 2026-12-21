import pandas as pd

from src.monitoring.drift import compute_drift

w = pd.read_parquet("data/processed/weekly_demand")
w["week_start"] = pd.to_datetime(w["week_start"])

for label, data in [
    ("through 2011-09-26", w[w["week_start"] <= "2011-09-26"]),
    ("through 2011-11-28 (latest)", w),
]:
    print(f"\n=== {label} ===")
    print(compute_drift(data).drop(columns=["data_through"]).to_string(index=False))