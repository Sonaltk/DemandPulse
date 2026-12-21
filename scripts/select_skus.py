import pandas as pd

w = pd.read_parquet("data/processed/weekly_demand")
w["week_start"] = pd.to_datetime(w["week_start"])

recent_cutoff = w["week_start"].max() - pd.Timedelta(weeks=51)  # the last 52 weeks

stats = w.groupby("stock_code").agg(
    weeks_of_history=("week_start", "count"),
    active_weeks=("units", lambda s: (s > 0).sum()),
    total_units=("units", "sum"),
)
stats["recent_active_weeks"] = (
    w[w["week_start"] >= recent_cutoff]
    .groupby("stock_code")["units"]
    .apply(lambda s: (s > 0).sum())
)
stats["recent_active_weeks"] = stats["recent_active_weeks"].fillna(0)

# Forecastable = at least a year of history AND still selling regularly
selected = stats[
    (stats["weeks_of_history"] >= 52) & (stats["recent_active_weeks"] >= 26)
]

print("SKUs total:    ", len(stats))
print("SKUs selected: ", len(selected))
print(f"Share of all units covered: {selected['total_units'].sum() / stats['total_units'].sum():.1%}")

sel = w[w["stock_code"].isin(selected.index)]
print(f"Zero-demand share among selected: {(sel['units'] == 0).mean():.1%}")

print("\nUnits per SKU-week (selected, non-zero weeks):")
print(sel.loc[sel["units"] > 0, "units"].describe(percentiles=[0.5, 0.9, 0.99]))