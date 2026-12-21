from datetime import datetime

import pytest
from pyspark.sql.types import (
    DoubleType, LongType, StringType, StructField, StructType, TimestampType,
)

from src.processing.clean_retail import clean_retail

# Same columns as the raw Online Retail II file
RAW_SCHEMA = StructType([
    StructField("Invoice", StringType()),
    StructField("StockCode", StringType()),
    StructField("Description", StringType()),
    StructField("Quantity", LongType()),
    StructField("InvoiceDate", TimestampType()),
    StructField("Price", DoubleType()),
    StructField("Customer ID", LongType()),
    StructField("Country", StringType()),
])

SALE_TIME = datetime(2011, 3, 1, 10, 30)


def row(invoice="500001", stock="85123A", qty=2, price=2.5, customer=12345):
    """One valid raw order line; override a field to break one rule."""
    return (invoice, stock, "WHITE HANGING HEART", qty, SALE_TIME, price, customer, "United Kingdom")


def run(spark, rows):
    df = spark.createDataFrame(rows, schema=RAW_SCHEMA)
    clean, report = clean_retail(df)
    return clean.collect(), report


def test_valid_row_is_kept_and_enriched(spark):
    rows, report = run(spark, [row(qty=4, price=2.5)])
    assert report["output_rows"] == 1
    assert rows[0]["invoice_no"] == "500001"          # columns are renamed
    assert str(rows[0]["order_date"]) == "2011-03-01"
    assert rows[0]["line_total"] == 10.0              # 4 x 2.5


def test_exact_duplicates_are_removed(spark):
    rows, report = run(spark, [row(), row()])
    assert len(rows) == 1
    assert report["removed_duplicates"] == 1


def test_same_invoice_different_products_is_not_a_duplicate(spark):
    rows, _ = run(spark, [row(stock="85123A"), row(stock="22423")])
    assert len(rows) == 2


def test_cancellation_invoices_are_removed(spark):
    rows, report = run(spark, [row(), row(invoice="C500002", qty=-1)])
    assert len(rows) == 1
    assert report["removed_cancellations"] == 1
    # The rules run in order, so the row was already gone before the quantity rule
    assert report["removed_quantity_not_positive"] == 0


@pytest.mark.parametrize("qty", [0, -3])
def test_non_positive_quantity_is_removed(spark, qty):
    rows, report = run(spark, [row(), row(invoice="500002", qty=qty)])
    assert len(rows) == 1
    assert report["removed_quantity_not_positive"] == 1


@pytest.mark.parametrize("price", [0.0, -5.0])
def test_non_positive_price_is_removed(spark, price):
    rows, report = run(spark, [row(), row(invoice="500002", price=price)])
    assert len(rows) == 1
    assert report["removed_price_not_positive"] == 1


@pytest.mark.parametrize("code", ["POST", "M", "D", "DOT", "BANK CHARGES", "ADJUST", "AMAZONFEE"])
def test_non_product_codes_are_removed(spark, code):
    rows, report = run(spark, [row(), row(invoice="500002", stock=code)])
    assert len(rows) == 1
    assert report["removed_non_product_codes"] == 1


@pytest.mark.parametrize("code", ["85123A", "22423", "10002", "15056BL"])
def test_real_product_codes_are_kept(spark, code):
    rows, _ = run(spark, [row(stock=code)])
    assert len(rows) == 1


def test_missing_customer_id_is_kept(spark):
    # 22% of the real data has no customer; demand forecasting doesn't need one
    rows, _ = run(spark, [row(customer=None)])
    assert len(rows) == 1


def test_report_adds_up(spark):
    rows, report = run(spark, [
        row(),                                  # kept
        row(),                                  # duplicate
        row(invoice="C500002", qty=-1),         # cancellation
        row(invoice="500003", qty=0),           # no quantity
        row(invoice="500004", price=0.0),       # no price
        row(invoice="500005", stock="POST"),    # not a product
        row(invoice="500006", stock="22423"),   # kept
    ])
    removed = sum(v for k, v in report.items() if k.startswith("removed_"))
    assert report["input_rows"] == 7
    assert report["output_rows"] == len(rows) == 2
    assert report["input_rows"] - removed == report["output_rows"]
    for rule in ("duplicates", "cancellations", "quantity_not_positive",
                 "price_not_positive", "non_product_codes"):
        assert report[f"removed_{rule}"] == 1