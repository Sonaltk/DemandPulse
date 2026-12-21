import argparse

from src.pipeline.stages import clean_stage, forecast_stage, weekly_stage

parser = argparse.ArgumentParser()
parser.add_argument("--as-of", default=None, help="only use data up to this date, e.g. 2011-06-26")
args = parser.parse_args()

print("CLEAN   ", clean_stage("data/raw/online_retail_II.parquet", "data/interim/clean", args.as_of))
print("WEEKLY  ", weekly_stage("data/interim/clean", "data/processed/weekly_demand"))
print("FORECAST", forecast_stage(
    "data/processed/weekly_demand", "models/forecaster.joblib", "data/processed/forecast_next_week.parquet"
))