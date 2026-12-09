
import csv
from pathlib import Path

import pendulum
from airflow.sdk import dag, task


RAW_DIR = Path("/opt/airflow/data/raw")
PROCESSED_DIR = Path("/opt/airflow/data/processed")


@dag(
    dag_id="demandpulse_sales_pipeline",
    description="Initial retail sales ingestion and processing pipeline",
    schedule="@daily",
    start_date=pendulum.datetime(2026, 11, 30, tz="UTC"),
    catchup=False,
    tags=["demandpulse", "data-engineering", "sales"],
)
def demandpulse_sales_pipeline():

    # TASK 1: Generate sample sales data
    @task
    def generate_sales_data():

        RAW_DIR.mkdir(parents=True, exist_ok=True)

        raw_file = RAW_DIR / "sales_sample.csv"

        sales_records = [
            {"transaction_id": "T001", "order_date": "2025-01-01", "store_id": "S01", "product_id": "P01", "sales_amount": 1200},
            {"transaction_id": "T002", "order_date": "2025-01-01", "store_id": "S01", "product_id": "P02", "sales_amount": 850},
            {"transaction_id": "T003", "order_date": "2025-01-02", "store_id": "S02", "product_id": "P01", "sales_amount": 1500},
            {"transaction_id": "T004", "order_date": "2025-01-02", "store_id": "S02", "product_id": "P03", "sales_amount": 2100},
            {"transaction_id": "T005", "order_date": "2025-01-03", "store_id": "S01", "product_id": "P02", "sales_amount": 950},
            {"transaction_id": "T006", "order_date": "2025-01-03", "store_id": "S03", "product_id": "P04", "sales_amount": 1800},
            {"transaction_id": "T007", "order_date": "2025-01-04", "store_id": "S01", "product_id": "P01", "sales_amount": 1350},
            {"transaction_id": "T008", "order_date": "2025-01-04", "store_id": "S03", "product_id": "P03", "sales_amount": 2400},
            {"transaction_id": "T009", "order_date": "2025-01-05", "store_id": "S02", "product_id": "P04", "sales_amount": 1750},
            {"transaction_id": "T010", "order_date": "2025-01-05", "store_id": "S01", "product_id": "P02", "sales_amount": 1100},
        ]
        
        with open(raw_file, "w", newline="") as file:
            writer = csv.DictWriter(
                file,
                fieldnames=sales_records[0].keys()
            )
            writer.writeheader()
            writer.writerows(sales_records)

        print(f"Generated {len(sales_records)} sales records")
        print(f"Saved raw data to: {raw_file}")

        return str(raw_file)

    # TASK 2: Validate the raw sales data

    @task
    def validate_sales_data(raw_file):

        from src.validation.validate_sales import validate_sales_data

        validate_sales_data(raw_file)

        return raw_file


    
    # TASK 3: Upload validated raw data to S3

    @task
    def upload_raw_to_s3(raw_file, logical_date=None):

        from src.aws.s3_client import upload_file_to_s3

        if logical_date is None:
            raise ValueError("Airflow logical_date was not provided")

        ingestion_date = logical_date.strftime("%Y-%m-%d")

        s3_key = (
            f"raw/ingestion_date={ingestion_date}/sales_sample.csv"
        )

        s3_uri = upload_file_to_s3(
            local_file=raw_file,
            s3_key=s3_key
        )

        print(f"Raw data stored at: {s3_uri}")

        return s3_uri

    
   
    
    # TASK 3: Transform and save processed data

    @task
    def transform_sales_data(raw_file, s3_uri):
        print(f"Processing data already uploaded to: {s3_uri}")

        from pyspark.sql import SparkSession
        from pyspark.sql.functions import (
            col,
            dayofweek,
            month,
            year,
            when,
            to_date
        )

        output_path = "/opt/airflow/data/processed/sales_parquet"

        spark = (
            SparkSession.builder
            .appName("DemandPulse-Sales-Processing")
            .master("local[*]")
            .config("spark.sql.shuffle.partitions", "4")
            .getOrCreate()
        )

        try:
            # 1. Read raw CSV
            df = (
                spark.read
                .option("header", True)
                .option("inferSchema", True)
                .csv(raw_file)
            )

            print("Original Schema:")
            df.printSchema()

            print(f"Input records: {df.count()}")

            # 2. Convert data types
            df = (
                df.withColumn(
                    "sales_amount",
                    col("sales_amount").cast("double")
                )
                .withColumn(
                    "order_date",
                    to_date(col("order_date"), "yyyy-MM-dd")
                )
            )

            # 3. Validate transformed values
            invalid_records = df.filter(
                col("sales_amount").isNull()
                | (col("sales_amount") <= 0)
                | col("order_date").isNull()
            ).count()

            if invalid_records > 0:
                raise ValueError(
                    f"Found {invalid_records} invalid records"
                )

            duplicate_records = (
                df.groupBy("transaction_id")
                .count()
                .filter(col("count") > 1)
                .count()
            )

            if duplicate_records > 0:
                raise ValueError(
                    f"Found {duplicate_records} duplicate transactions"
                )

            # 4. Feature engineering
            df = (
                df.withColumn("year", year("order_date"))
                .withColumn("month", month("order_date"))
                .withColumn("day_of_week", dayofweek("order_date"))
                .withColumn(
                    "sales_category",
                    when(col("sales_amount") < 1000, "Low")
                    .when(col("sales_amount") < 2000, "Medium")
                    .otherwise("High")
                )
            )

            # 5. Save as partitioned Parquet
            (
                df.write
                .mode("overwrite")
                .partitionBy("year", "month")
                .parquet(output_path)
            )

            print("Spark transformation completed!")
            print(f"Output records: {df.count()}")
            print(f"Saved Parquet dataset: {output_path}")

            return output_path

        finally:
            spark.stop()


    # TASK 5: Upload processed Parquet data to S3

    @task
    def upload_processed_to_s3(processed_path):

        from src.aws.s3_client import upload_directory_to_s3

        s3_prefix = "processed/sales"

        uploaded_files = upload_directory_to_s3(
            local_dir=processed_path,
            s3_prefix=s3_prefix
        )

        print(f"Uploaded {len(uploaded_files)} Parquet files to S3.")

        return uploaded_files


    
    # TASK 6: Load processed sales data into PostgreSQL

    @task
    def load_to_postgres(processed_path, uploaded_files):

        if not uploaded_files:
            raise ValueError(
                "No Parquet files were uploaded to S3."
            )

        from src.database.load_parquet_to_postgres import (
            load_sales_to_postgres
        )

        count = load_sales_to_postgres(
            parquet_path=processed_path
        )

        print(
            f"Successfully loaded {count} records into PostgreSQL."
        )

        return count




    
    raw_file = generate_sales_data()

    validated_file = validate_sales_data(raw_file)

    s3_uri = upload_raw_to_s3(validated_file)

    processed_path = transform_sales_data(
        validated_file,
        s3_uri
    )

    uploaded_files = upload_processed_to_s3(
        processed_path
    )

    load_to_postgres(
        processed_path,
        uploaded_files
    )


# Register the DAG
demandpulse_sales_pipeline()
