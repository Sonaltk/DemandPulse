from datetime import timedelta

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F


def weekly_demand(df: DataFrame) -> DataFrame:
    """Turn cleaned order lines into one row per SKU per full week."""
    spark = SparkSession.getActiveSession()

    # Weeks start on Monday
    df = df.withColumn("week_start", F.date_trunc("week", "order_date").cast("date"))

    # Find the first and last COMPLETE week
    mn, mx = df.agg(F.min("order_date"), F.max("order_date")).first()
    first_week = mn if mn.weekday() == 0 else mn + timedelta(days=7 - mn.weekday())
    this_monday = mx - timedelta(days=mx.weekday())
    last_week = this_monday if mx.weekday() == 6 else this_monday - timedelta(days=7)

    # Sum up each SKU's sales per week
    weekly = (
        df.groupBy("stock_code", "week_start")
        .agg(
            F.sum("quantity").alias("units"),
            F.round(F.sum("line_total"), 2).alias("revenue"),
            F.countDistinct("invoice_no").alias("orders"),
            F.round(F.avg("unit_price"), 2).alias("avg_price"),
        )
        .filter((F.col("week_start") >= F.lit(first_week)) & (F.col("week_start") <= F.lit(last_week)))
    )

    # A calendar with one row per week
    weeks = spark.range(1).select(
        F.explode(
            F.sequence(F.lit(first_week), F.lit(last_week), F.expr("interval 7 days"))
        ).alias("week_start")
    )

    # Each SKU's series starts at its first sale
    first_sale = weekly.groupBy("stock_code").agg(F.min("week_start").alias("first_week"))
    grid = (
        first_sale.crossJoin(weeks)
        .filter(F.col("week_start") >= F.col("first_week"))
        .drop("first_week")
    )

    # Add the real numbers; weeks with no sales become 0
    return (
        grid.join(weekly, ["stock_code", "week_start"], "left")
        .fillna({"units": 0, "revenue": 0.0, "orders": 0})
    )