
import os
from pathlib import Path

import pyarrow.dataset as ds
from psycopg2.extras import execute_values

from src.database.postgres_client import get_postgres_connection


# Resolve project root automatically.
# Works locally and inside the Airflow Docker container.
PROJECT_ROOT = Path(__file__).resolve().parents[2]

PARQUET_PATH = Path(
    os.getenv(
        "PARQUET_PATH",
        str(PROJECT_ROOT / "data" / "processed" / "sales_parquet")
    )
)

SQL_PATH = Path(__file__).parent / "create_tables.sql"


def load_sales_to_postgres(parquet_path=None):
    """Load processed Parquet sales data into PostgreSQL."""

    # Allow Airflow to pass a custom path if needed.
    input_path = Path(parquet_path) if parquet_path else PARQUET_PATH

    if not input_path.exists():
        raise FileNotFoundError(
            f"Parquet dataset not found: {input_path}"
        )

    # 1. Read Parquet, including Hive partition columns.
    dataset = ds.dataset(
        str(input_path),
        format="parquet",
        partitioning="hive"
    )

    table = dataset.to_table()
    records = table.to_pylist()

    if not records:
        raise ValueError("No records found in the Parquet dataset.")

    # 2. Prepare records in database column order.
    rows = [
        (
            r["transaction_id"],
            r["order_date"],
            r["store_id"],
            r["product_id"],
            r["sales_amount"],
            r["day_of_week"],
            r["sales_category"],
            r["year"],
            r["month"],
        )
        for r in records
    ]

    conn = get_postgres_connection()

    try:
        with conn.cursor() as cursor:

            # 3. Create staging table if it doesn't exist.
            cursor.execute(SQL_PATH.read_text())

            # 4. Replace previous staging snapshot.
            cursor.execute("TRUNCATE TABLE stg_sales;")

            # 5. Bulk insert records.
            insert_query = """
                INSERT INTO stg_sales (
                    transaction_id,
                    order_date,
                    store_id,
                    product_id,
                    sales_amount,
                    day_of_week,
                    sales_category,
                    year,
                    month
                )
                VALUES %s
            """

            execute_values(cursor, insert_query, rows)

            # 6. Verify inserted record count.
            cursor.execute("SELECT COUNT(*) FROM stg_sales;")
            count = cursor.fetchone()[0]

        conn.commit()

        print(f"Successfully loaded {count} records into stg_sales.")

        return count

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


if __name__ == "__main__":
    load_sales_to_postgres()
