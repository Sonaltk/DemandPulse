
import great_expectations as gx

from pyspark.sql import SparkSession


def validate_sales_data(raw_file: str):

    # 1. Initialize Spark
    spark = (
        SparkSession.builder
        .appName("DemandPulse-Data-Validation")
        .master("local[*]")
        .getOrCreate()
    )

    try:
        # 2. Read raw sales data
        df = (
            spark.read
            .option("header", True)
            .option("inferSchema", True)
            .csv(raw_file)
        )

        # 3. Initialize Great Expectations context
        context = gx.get_context()

        # 4. Register Spark as a data source
        data_source = context.data_sources.add_spark(
            name="demandpulse_sales_source"
        )

        # 5. Register our DataFrame as a data asset
        data_asset = data_source.add_dataframe_asset(
            name="raw_sales_data"
        )

        # 6. Create a batch definition
        batch_definition = (
            data_asset.add_batch_definition_whole_dataframe(
                "sales_batch"
            )
        )

        # 7. Pass Spark DataFrame to Great Expectations
        batch = batch_definition.get_batch(
            batch_parameters={"dataframe": df}
        )

        # 8. Define data quality expectations
        expectations = [
            gx.expectations.ExpectColumnValuesToNotBeNull(
                column="transaction_id"
            ),

            gx.expectations.ExpectColumnValuesToBeUnique(
                column="transaction_id"
            ),

            gx.expectations.ExpectColumnValuesToNotBeNull(
                column="order_date"
            ),

            gx.expectations.ExpectColumnValuesToNotBeNull(
                column="store_id"
            ),

            gx.expectations.ExpectColumnValuesToNotBeNull(
                column="product_id"
            ),

            gx.expectations.ExpectColumnValuesToBeBetween(
                column="sales_amount",
                min_value=0.01
            ),
        ]

        # 9. Execute validations
        failed_expectations = []

        print("\n========== DATA QUALITY REPORT ==========\n")

        for expectation in expectations:

            result = batch.validate(expectation)

            expectation_name = type(expectation).__name__

            print(
                f"{expectation_name}: "
                f"{'PASSED' if result.success else 'FAILED'}"
            )

            if not result.success:
                failed_expectations.append(expectation_name)

        print("\n=========================================\n")

        # 10. Stop pipeline if validation fails
        if failed_expectations:

            raise ValueError(
                "Data quality validation failed: "
                + ", ".join(failed_expectations)
            )

        print("All data quality checks passed!")

        return True

    finally:
        spark.stop()
