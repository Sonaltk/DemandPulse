import pandas as pd

from src.training.features import add_forecast_week, build_features, select_skus
from src.training.forecaster import forecast, save, train

w = pd.read_parquet("data/processed/weekly_demand")
w["week_start"] = pd.to_datetime(w["week_start"])

skus = select_skus(w)
w = w[w["stock_code"].isin(skus)]
data_through = w["week_start"].max()

feats = build_features(add_forecast_week(w))
model, cols = train(feats)
save(model, cols, data_through)

preds = forecast(feats, model, cols)
preds.to_parquet("data/processed/forecast_next_week.parquet", index=False)

print("data through week of:", data_through.date())
print("forecast week:       ", preds["forecast_week"].iloc[0].date())
print("SKUs forecast:       ", len(preds))
print("total forecast units:", round(preds["forecast_units"].sum()))
print("last week's actual:  ", int(w[w["week_start"] == data_through]["units"].sum()))
print("\nTop 5 SKUs by forecast:")
print(preds.nlargest(5, "forecast_units").to_string(index=False))