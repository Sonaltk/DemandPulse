from pyspark.sql import DataFrame
from pyspark.sql import functions as F

RENAME = {
    "Invoice": "invoice_no",
    "StockCode": "stock_code",
    "Description": "description",
    "Quantity": "quantity",
    "InvoiceDate": "invoice_ts",
    "Price": "unit_price",
    "Customer ID": "customer_id",
    "Country": "country",
}


def clean_retail(df: DataFrame):
    """Clean raw Online Retail II rows. Returns (clean_df, report)."""
    for old, new in RENAME.items():
        df = df.withColumnRenamed(old, new)

    df = df.cache()
    before = df.count()
    report = {"input_rows": before}

    # Each rule is applied in order; the report says how many rows it removed.
    steps = [
        ("duplicates", lambda d: d.dropDuplicates()),
        ("cancellations", lambda d: d.filter(~F.col("invoice_no").startswith("C"))),
        ("quantity_not_positive", lambda d: d.filter(F.col("quantity") > 0)),
        ("price_not_positive", lambda d: d.filter(F.col("unit_price") > 0)),
        ("non_product_codes", lambda d: d.filter(F.col("stock_code").rlike("^[0-9]{5}"))),
    ]

    for name, step in steps:
        df = step(df)
        after = df.count()
        report[f"removed_{name}"] = before - after
        before = after

    df = (
        df.withColumn("order_date", F.to_date("invoice_ts"))
        .withColumn("line_total", F.round(F.col("quantity") * F.col("unit_price"), 2))
    )

    report["output_rows"] = before
    return df, report