from datetime import date

from pyspark.sql.types import (
    DateType, DoubleType, LongType, StringType, StructField, StructType,
)

from src.processing.weekly_demand import weekly_demand

CLEAN_SCHEMA = StructType([
    StructField("invoice_no", StringType()),
    StructField("stock_code", StringType()),
    StructField("quantity", LongType()),
    StructField("unit_price", DoubleType()),
    StructField("order_date", DateType()),
    StructField("line_total", DoubleType()),
])


def sale(stock, day, qty=1, price=2.0, invoice=None):
    return (invoice or f"{stock}-{day}", stock, qty, price, day, qty * price)


def run(spark, sales):
    """Return the weekly table as {(sku, week_start): row}."""
    df = spark.createDataFrame(sales, schema=CLEAN_SCHEMA)
    return {(r["stock_code"], r["week_start"]): r for r in weekly_demand(df).collect()}


# 2011-01-03 is a Monday, so weeks start on Jan 3, 10, 17, 24

def test_week_without_sales_becomes_zero(spark):
    result = run(spark, [
        sale("A", date(2011, 1, 3), qty=5),
        sale("A", date(2011, 1, 23), qty=7),   # Sunday: the week of Jan 17 is complete
    ])
    assert result[("A", date(2011, 1, 3))]["units"] == 5
    assert result[("A", date(2011, 1, 10))]["units"] == 0
    assert result[("A", date(2011, 1, 10))]["avg_price"] is None
    assert result[("A", date(2011, 1, 17))]["units"] == 7


def test_series_starts_at_the_skus_first_sale(spark):
    result = run(spark, [
        sale("A", date(2011, 1, 3), qty=5),
        sale("B", date(2011, 1, 11), qty=3),    # first sold in the week of Jan 10
        sale("A", date(2011, 1, 23), qty=1),
    ])
    assert ("B", date(2011, 1, 3)) not in result  # no fake zeros before launch
    assert result[("B", date(2011, 1, 10))]["units"] == 3
    assert result[("B", date(2011, 1, 17))]["units"] == 0


def test_partial_final_week_is_dropped(spark):
    result = run(spark, [
        sale("A", date(2011, 1, 3), qty=5),
        sale("A", date(2011, 1, 17), qty=7),
        sale("A", date(2011, 1, 26), qty=99),   # Wednesday: the week of Jan 24 is incomplete
        sale("C", date(2011, 1, 26), qty=4),
    ])
    assert max(week for sku, week in result if sku == "A") == date(2011, 1, 17)
    assert not any(sku == "C" for sku, _ in result)
    assert all(r["units"] != 99 for r in result.values())


def test_partial_first_week_is_dropped(spark):
    result = run(spark, [
        sale("A", date(2010, 12, 29), qty=50),  # Wednesday: the week of Dec 27 is incomplete
        sale("A", date(2011, 1, 3), qty=5),
        sale("A", date(2011, 1, 9), qty=1),     # Sunday
    ])
    assert set(result) == {("A", date(2011, 1, 3))}
    assert result[("A", date(2011, 1, 3))]["units"] == 6


def test_aggregates_within_a_week(spark):
    result = run(spark, [
        sale("A", date(2011, 1, 3), qty=2, price=2.0, invoice="i1"),
        sale("A", date(2011, 1, 4), qty=3, price=4.0, invoice="i2"),
        sale("A", date(2011, 1, 9), qty=1, price=6.0, invoice="i2"),  # same invoice, second line
    ])
    week = result[("A", date(2011, 1, 3))]
    assert week["units"] == 6
    assert week["revenue"] == 22.0     # 4 + 12 + 6
    assert week["orders"] == 2         # i1 and i2: a repeated invoice counts once
    assert week["avg_price"] == 4.0