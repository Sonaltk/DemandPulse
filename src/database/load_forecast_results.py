import io
from pathlib import Path

import pandas as pd

from src.database.postgres_client import get_postgres_connection

SCHEMA_SQL = Path(__file__).parent / "schema_forecast.sql"

WEEKLY_COLS = ["stock_code", "week_start", "units", "revenue", "orders", "avg_price"]
FORECAST_COLS = ["stock_code", "forecast_week", "data_through", "model_units",
                 "baseline_units", "forecast_units", "run_id"]


def _copy(cursor, df: pd.DataFrame, table: str, columns: list):
    """Bulk-load a DataFrame with COPY (empty cells become NULL)."""
    buf = io.StringIO()
    df[columns].to_csv(buf, index=False, header=False)
    buf.seek(0)
    cursor.copy_expert(
        f"COPY {table} ({', '.join(columns)}) FROM STDIN WITH (FORMAT csv)", buf
    )


def load_results(weekly_path, forecast_path, run_id, as_of, report) -> dict:
    weekly = pd.read_parquet(weekly_path)
    fc = pd.read_parquet(forecast_path)

    weekly["week_start"] = pd.to_datetime(weekly["week_start"]).dt.strftime("%Y-%m-%d")
    fc["forecast_week"] = pd.to_datetime(fc["forecast_week"]).dt.strftime("%Y-%m-%d")
    fc["data_through"] = report["data_through"]
    fc["run_id"] = run_id

    conn = get_postgres_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(SCHEMA_SQL.read_text())

            # History: load into a temp table, then upsert into the real one
            cur.execute("CREATE TEMP TABLE tmp_weekly (LIKE weekly_demand) ON COMMIT DROP")
            _copy(cur, weekly, "tmp_weekly", WEEKLY_COLS)
            cur.execute("""
                INSERT INTO weekly_demand
                SELECT * FROM tmp_weekly
                ON CONFLICT (stock_code, week_start) DO UPDATE SET
                    units = EXCLUDED.units, revenue = EXCLUDED.revenue,
                    orders = EXCLUDED.orders, avg_price = EXCLUDED.avg_price
            """)

            # Forecasts: replace this data_through's forecast, keep all others
            cur.execute("DELETE FROM forecasts WHERE data_through = %s", (report["data_through"],))
            _copy(cur, fc, "forecasts", FORECAST_COLS)

            cur.execute("""
                INSERT INTO pipeline_runs
                    (run_id, as_of, data_through, forecast_week, skus, total_forecast_units)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (run_id) DO UPDATE SET
                    finished_at = now(), as_of = EXCLUDED.as_of,
                    data_through = EXCLUDED.data_through,
                    forecast_week = EXCLUDED.forecast_week, skus = EXCLUDED.skus,
                    total_forecast_units = EXCLUDED.total_forecast_units
            """, (run_id, as_of, report["data_through"], report["forecast_week"],
                  report["skus"], report["total_forecast_units"]))
        conn.commit()
        return {"weekly_rows": len(weekly), "forecast_rows": len(fc)}
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()