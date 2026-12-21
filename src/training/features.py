import pandas as pd


def select_skus(w: pd.DataFrame, min_history=52, min_recent_active=26) -> list:
    """Keep SKUs with enough history that are still selling regularly."""
    cutoff = w["week_start"].max() - pd.Timedelta(weeks=51)
    history = w.groupby("stock_code")["week_start"].count()
    recent = (
        w[w["week_start"] >= cutoff]
        .assign(active=lambda d: d["units"] > 0)
        .groupby("stock_code")["active"].sum()
        .reindex(history.index, fill_value=0)
    )
    keep = history[(history >= min_history) & (recent >= min_recent_active)]
    return list(keep.index)


def build_features(w: pd.DataFrame) -> pd.DataFrame:
    """One row per SKU-week. Every feature only looks at the past."""
    w = w.sort_values(["stock_code", "week_start"]).reset_index(drop=True)
    sku = w["stock_code"]
    units = w.groupby("stock_code")["units"]

    # What sold 1, 2, 4, 8 and 52 weeks ago
    for k in (1, 2, 4, 8, 52):
        w[f"lag_{k}"] = units.shift(k)

    # Recent average and volatility, computed on last week's values onwards
    past = units.shift(1)
    w["roll_mean_4"] = past.groupby(sku).transform(lambda s: s.rolling(4, min_periods=2).mean())
    w["roll_mean_8"] = past.groupby(sku).transform(lambda s: s.rolling(8, min_periods=2).mean())
    w["roll_std_4"] = past.groupby(sku).transform(lambda s: s.rolling(4, min_periods=2).std())

    # Last known price (carried forward through weeks with no sales)
    price = w.groupby("stock_code")["avg_price"].ffill()
    w["price_lag_1"] = price.groupby(sku).shift(1)

    # Longer-run level and trend
    w["roll_mean_26"] = past.groupby(sku).transform(lambda s: s.rolling(26, min_periods=8).mean())
    w["trend_4_vs_26"] = w["roll_mean_4"] / (w["roll_mean_26"] + 1)

    # How regularly the SKU sells, and how old it is
    active_past = (w["units"] > 0).astype(float).groupby(sku).shift(1)
    w["active_rate_8"] = active_past.groupby(sku).transform(lambda s: s.rolling(8, min_periods=2).mean())
    w["sku_age_weeks"] = w.groupby("stock_code").cumcount()

    # Overall demand across all SKUs last week vs. its recent average
    total = w.groupby("week_start")["units"].sum()
    w["market_momentum"] = w["week_start"].map(total.shift(1) / total.shift(1).rolling(8, min_periods=2).mean())

    # Calendar
    w["week_of_year"] = w["week_start"].dt.isocalendar().week.astype(int)
    w["month"] = w["week_start"].dt.month

    # The first week of each SKU has no history, so drop it
    return w.dropna(subset=["lag_1"]).reset_index(drop=True)


def add_forecast_week(w: pd.DataFrame) -> pd.DataFrame:
    """Append one empty future week per SKU, so features can be built for it."""
    next_week = w["week_start"].max() + pd.Timedelta(weeks=1)
    future = pd.DataFrame({"stock_code": w["stock_code"].unique(), "week_start": next_week})
    future["units"] = float("nan")  # unknown, that's what we predict
    return pd.concat([w, future], ignore_index=True)