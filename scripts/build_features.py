import pandas as pd

from src.training.features import build_features, select_skus

w = pd.read_parquet("data/processed/weekly_demand")
w["week_start"] = pd.to_datetime(w["week_start"])

skus = select_skus(w)
feats = build_features(w[w["stock_code"].isin(skus)])

feats.to_parquet("data/features/features.parquet", index=False)

print("SKUs:", len(skus))
print("shape:", feats.shape)
print("weeks:", feats["week_start"].min().date(), "to", feats["week_start"].max().date())
print("\nMissing values per column:")
print(feats.isna().sum())
print()
print(feats[feats["stock_code"] == feats["stock_code"].iloc[0]].tail(3).T)