import pandas as pd
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

from src.processing.clean_retail import clean_retail
from src.processing.weekly_demand import weekly_demand
from src.training.features import add_forecast_week, build_features, select_skus
from src.training.forecaster import forecast, save, train


def get_spark(name: str) -> SparkSession:
    return (
        SparkSession.builder.master("local[*]").appName(name)
        .config("spark.sql.shuffle.partitions", "8")
        .getOrCreate()
    )


def clean_stage(raw_path: str, out_path: str, as_of: str | None = None) -> dict:
    """Raw Parquet -> cleaned Parquet. as_of drops everything after that date."""
    spark = get_spark("demandpulse-clean")
    try:
        df = spark.read.parquet(raw_path)
        if as_of:
            df = df.filter(F.to_date("InvoiceDate") <= F.lit(as_of).cast("date"))
        clean, report = clean_retail(df)
        clean.write.mode("overwrite").parquet(out_path)
        return report
    finally:
        spark.stop()


def weekly_stage(clean_path: str, out_path: str) -> dict:
    """Cleaned order lines -> one row per SKU per complete week."""
    spark = get_spark("demandpulse-weekly")
    try:
        weekly = weekly_demand(spark.read.parquet(clean_path))
        weekly.write.mode("overwrite").parquet(out_path)
        out = spark.read.parquet(out_path)
        return {
            "rows": out.count(),
            "last_week": str(out.agg(F.max("week_start")).first()[0]),
        }
    finally:
        spark.stop()


def forecast_stage(weekly_path: str, model_path: str, forecast_path: str) -> dict:
    """Weekly demand -> trained model + forecast for the next week."""
    w = pd.read_parquet(weekly_path)
    w["week_start"] = pd.to_datetime(w["week_start"])

    w = w[w["stock_code"].isin(select_skus(w))]
    data_through = w["week_start"].max()

    feats = build_features(add_forecast_week(w))
    model, cols = train(feats)
    save(model, cols, data_through, model_path)

    preds = forecast(feats, model, cols)
    preds.to_parquet(forecast_path, index=False)
    return {
        "data_through": str(data_through.date()),
        "forecast_week": str(preds["forecast_week"].iloc[0].date()),
        "skus": len(preds),
        "total_forecast_units": float(preds["forecast_units"].sum()),
    }