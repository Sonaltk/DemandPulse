import great_expectations as gx
from pyspark.sql import SparkSession

EXPECTED_COLUMNS = [
    "Invoice", "StockCode", "Description", "Quantity",
    "InvoiceDate", "Price", "Customer ID", "Country",
]
MUST_BE_PRESENT = ["Invoice", "StockCode", "InvoiceDate", "Quantity", "Price", "Country"]


def validate_retail_raw(parquet_path: str):
    spark = (
        SparkSession.builder.master("local[*]")
        .appName("DemandPulse-Raw-Validation").getOrCreate()
    )
    try:
        df = spark.read.parquet(parquet_path)

        context = gx.get_context()
        source = context.data_sources.add_spark(name="retail_source")
        asset = source.add_dataframe_asset(name="raw_retail")
        batch_def = asset.add_batch_definition_whole_dataframe("retail_batch")
        batch = batch_def.get_batch(batch_parameters={"dataframe": df})

        expectations = [
            gx.expectations.ExpectTableColumnsToMatchSet(column_set=EXPECTED_COLUMNS),
            gx.expectations.ExpectTableRowCountToBeBetween(min_value=100_000, max_value=10_000_000),
        ] + [
            gx.expectations.ExpectColumnValuesToNotBeNull(column=c) for c in MUST_BE_PRESENT
        ]

        failed = []
        print("\n====== RAW DATA CHECKS ======")
        for exp in expectations:
            result = batch.validate(exp)
            label = type(exp).__name__ + (f"({exp.column})" if hasattr(exp, "column") else "")
            print(f"{label}: {'PASSED' if result.success else 'FAILED'}")
            if not result.success:
                failed.append(label)

        if failed:
            raise ValueError("Raw data validation failed: " + ", ".join(failed))
        print("All raw data checks passed.")
    finally:
        spark.stop()