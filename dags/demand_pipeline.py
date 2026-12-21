import pendulum
from airflow.sdk import Param, dag, task

BASE = "/opt/airflow"
RAW_PARQUET = f"{BASE}/data/raw/online_retail_II.parquet"
CLEAN_PATH = f"{BASE}/data/interim/clean"
WEEKLY_PATH = f"{BASE}/data/processed/weekly_demand"
MODEL_PATH = f"{BASE}/models/forecaster.joblib"
FORECAST_PATH = f"{BASE}/data/processed/forecast_next_week.parquet"


def _run_date(logical_date):
    # Manual runs may not have a logical_date
    return (logical_date or pendulum.now("UTC")).strftime("%Y-%m-%d")


'''@dag(
    dag_id="demandpulse_forecast_pipeline",
    description="Online Retail II -> clean -> weekly demand -> next-week forecast",
    schedule=None,
    start_date=pendulum.datetime(2026, 12, 1, tz="UTC"),
    catchup=False,
    params={"as_of": Param(None, type=["null", "string"],
                           description="Only use data up to this date (YYYY-MM-DD). Empty = all data.")},
    tags=["demandpulse", "forecasting"],
)'''

@dag(
    dag_id="demandpulse_forecast_pipeline",
    description="Online Retail II -> clean -> weekly demand -> next-week forecast",
    schedule=None,
    start_date=pendulum.datetime(2026, 12, 1, tz="UTC"),
    catchup=False,
    max_active_runs=1,
    params={"as_of": Param(None, type=["null", "string"],
                           description="Only use data up to this date (YYYY-MM-DD). Empty = all data.")},
    tags=["demandpulse", "forecasting"],
    default_args={"retries": 2, "retry_delay": pendulum.duration(seconds=60)},
)
def demandpulse_forecast_pipeline():

    @task
    def validate_raw():
        from src.validation.validate_retail import validate_retail_raw
        validate_retail_raw(RAW_PARQUET)
        return RAW_PARQUET

    @task
    def upload_raw_to_s3(raw_path, logical_date=None):
        from src.aws.s3_client import upload_file_to_s3
        key = f"raw/ingestion_date={_run_date(logical_date)}/online_retail_II.parquet"
        return upload_file_to_s3(local_file=raw_path, s3_key=key)

    @task
    def clean(raw_path, s3_uri, params=None):
        from src.pipeline.stages import clean_stage
        as_of = (params or {}).get("as_of") or None
        print(f"Raw data safely stored at {s3_uri}; as_of={as_of}")
        print(clean_stage(raw_path, CLEAN_PATH, as_of))
        return CLEAN_PATH

    @task
    def weekly(clean_path):
        from src.pipeline.stages import weekly_stage
        print(weekly_stage(clean_path, WEEKLY_PATH))
        return WEEKLY_PATH

    @task
    def forecast(weekly_path):
        from src.pipeline.stages import forecast_stage
        report = forecast_stage(weekly_path, MODEL_PATH, FORECAST_PATH)
        print(report)
        return report

    @task
    def upload_results_to_s3(report, logical_date=None):
        from src.aws.s3_client import upload_file_to_s3
        day = _run_date(logical_date)
        week = report["forecast_week"]
        upload_file_to_s3(local_file=FORECAST_PATH,
                          s3_key=f"forecasts/run_date={day}/forecast_week={week}/forecast.parquet")
        
        return upload_file_to_s3(local_file=MODEL_PATH,
                                 s3_key=f"models/run_date={day}/forecaster.joblib")

    @task
    def load_to_postgres(weekly_path, report, run_id=None, params=None):
        from src.database.load_forecast_results import load_results
        as_of = (params or {}).get("as_of") or None
        counts = load_results(weekly_path, FORECAST_PATH, run_id, as_of, report)
        print(counts)
        return counts

    @task
    def drift(weekly_path, run_id=None):
        import pandas as pd
        from src.monitoring.drift import compute_drift, save_drift
        df = compute_drift(pd.read_parquet(weekly_path))
        save_drift(df, run_id)
        print(df.to_string(index=False))
        return df["status"].value_counts().to_dict()
    raw = validate_raw()
    s3_uri = upload_raw_to_s3(raw)
    cleaned = clean(raw, s3_uri)
    weekly_path = weekly(cleaned)
    drift(weekly_path)
    report = forecast(weekly_path)
    upload_results_to_s3(report)
    load_to_postgres(weekly_path, report)


demandpulse_forecast_pipeline()