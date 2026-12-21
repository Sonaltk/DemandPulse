# DemandPulse
 
[![CI](https://github.com/Sonaltk/DemandPulse/actions/workflows/ci.yml/badge.svg)](https://github.com/Sonaltk/DemandPulse/actions/workflows/ci.yml)
 
An end-to-end weekly demand forecasting pipeline for retail, built on the [Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii) dataset (about 1M transactions from a UK online retailer, Dec 2009 to Dec 2011). It cleans the raw data, builds weekly demand per product, forecasts next week, stores everything in Postgres, serves forecasts through an API, and monitors forecast accuracy, data drift and API health.
 
The focus is the engineering around the model: orchestration, data quality, repeatability, monitoring and tests. The model is deliberately simple, and the results section says honestly how much it adds.
 
## Architecture
 
```mermaid
flowchart LR
    RAW["Online Retail II<br/>Excel to Parquet"] --> V
 
    subgraph Airflow DAG
        V["Validate raw data<br/>Great Expectations"] --> U["Upload raw to S3"]
        U --> C["Clean<br/>PySpark"]
        C --> W["Weekly demand per SKU<br/>PySpark"]
        W --> F["Train and forecast<br/>LightGBM + 8-week average"]
        W --> D["Drift check<br/>PSI and KS"]
    end
 
    F --> S3[("S3<br/>raw, forecasts, models")]
    F --> PG[("PostgreSQL")]
    W --> PG
    D --> PG
    PG --> DBT["dbt marts and tests"]
    PG --> API["FastAPI"]
    PG --> GR["Grafana"]
    API --> PR["Prometheus"] --> GR
```
 
| Layer | Tools |
|---|---|
| Orchestration | Apache Airflow 3 (CeleryExecutor), one DAG with an `as_of` parameter for replaying history |
| Processing | PySpark: cleaning with a per-rule report, weekly aggregation |
| Data quality | Great Expectations on raw data, dbt tests on the marts |
| Model | LightGBM (Tweedie loss) blended 50/50 with an 8-week moving average |
| Storage | S3 for raw data, forecasts and model files; PostgreSQL for results |
| Serving | FastAPI in Docker, reading the latest forecast from Postgres |
| Monitoring | Prometheus (API metrics), Grafana (accuracy, drift, API dashboards, provisioned from files) |
| Quality | pytest suite run in GitHub Actions on every push |
 
## What the pipeline does
 
1. **Validate** the raw file's structure (columns, nulls, row count). Business rules are applied later, because raw data legitimately contains returns and zero prices.
2. **Clean** with five ordered rules, reporting how many rows each one removes: duplicates, cancellation invoices, non-positive quantity, non-positive price, and non-product stock codes such as `POST` and `BANK CHARGES`. About 94% of rows survive (1,067,371 in, 1,003,214 out).
3. **Aggregate** to one row per SKU per complete week. The incomplete first and last weeks are dropped, weeks with no sales become zero, and each series starts at the SKU's first sale.
4. **Select** forecastable SKUs: at least 52 weeks of history and active in at least half of the last 52 weeks. This leaves about 1,600 SKUs covering roughly 75% of units sold.
5. **Forecast** next week using lag, rolling and calendar features. Every feature looks only at the past, and a test checks this.
6. **Load** history, forecasts and run metadata into Postgres, repeatably: re-running on the same data does not duplicate rows.
7. **Monitor** drift (PSI and KS statistic per feature) after every run.
 
## Results
 
To measure accuracy without waiting for new data, I replayed the pipeline as if it were each Sunday from 2011-09-04 to 2011-11-27. Each replay only used data available at that time, and its forecast was scored against what actually sold the following week. That gives 13 out-of-time forecasts.
 
| Method | Average WAPE | Weeks it was best |
|---|---|---|
| Blend (shipped) | 63.9% | 11 of 13 vs. the plain average |
| 8-week moving average | 64.6% | |
| LightGBM alone | 65.9% | |
 
WAPE is total absolute error divided by total actual units, which stays meaningful when many weeks are zero.
 
What this says, honestly:
 
- Weekly demand per SKU is very noisy, and a simple moving average is a strong baseline.
- The blend beats it in 11 of 13 weeks, but only by about 0.7 percentage points on average. LightGBM alone is worse than the average.
- Error falls as volume builds toward Christmas (52 to 59% WAPE in the last four weeks, with bias near zero).
- A single-window test looked better for the model than the rolling backtest did, which is why the replay exists.
 
Caveats: the SKU selection step uses the most recent year of activity, so absolute WAPE is somewhat optimistic (it affects all methods equally). Results are from one dataset and one season.
 
## Monitoring
 
- **Forecast accuracy** dashboard: WAPE of the blend, the baseline and the model by week, bias, and forecast versus actual totals.
- **Data drift** dashboard: PSI per feature with warn (0.1) and drift (0.2) thresholds. During the replay, the trend feature drifted gradually through the autumn and crossed the warn line in the last two weeks, while accuracy was at its best. Drift alone is not damage, so the alert logic separates the two: a drift warning needs a feature outside the "ok" band for two weeks running, and a performance alert needs the blend to be worse than the baseline three weeks in a row.
- **API metrics** dashboard: request rate by endpoint and status, p95 latency, error count.
 
<!-- Add screenshots here, for example:
![Forecast accuracy](docs/img/forecast_accuracy.png)
![Drift](docs/img/drift.png)
![API metrics](docs/img/api_metrics.png)
-->
 
## API
 
| Endpoint | Returns |
|---|---|
| `GET /health` | `ok`, or 503 if the database is unreachable |
| `GET /model-info` | The latest run: data cutoff, forecast week, SKU count |
| `GET /forecast/{stock_code}` | Latest forecast for one SKU (404 if unknown) |
| `GET /forecast?top=10` | Largest forecasts for the latest run |
| `GET /metrics` | Prometheus metrics |
 
## Repository layout
 
```
dags/            Airflow DAG
src/
  processing/    PySpark cleaning and weekly aggregation
  validation/    Great Expectations checks
  training/      features, forecaster
  pipeline/      stage functions called by the DAG
  monitoring/    drift calculation
  database/      Postgres schema and loaders
  aws/           S3 helpers
api/             FastAPI service (Dockerfile included)
demandpulse_dbt/ dbt models and tests
monitoring/      Prometheus config, Grafana provisioning and dashboards
scripts/         conversion, replay and local test runners
tests/           pytest suite
```
 
## Run it locally
 
Prerequisites: Docker Desktop (give it 6 to 8 GB of memory, since Spark runs inside the worker container) and an AWS profile with access to an S3 bucket.
 
```bash
# 1. Configuration
cp .env.example .env            # then fill in the values
 
# 2. Data: download Online Retail II from UCI into data/raw/, then convert once
python -m pip install pandas openpyxl pyarrow
python scripts/convert_to_parquet.py
 
# 3. Start everything
docker compose up -d
 
# 4. Run the pipeline
docker compose exec airflow-scheduler airflow dags unpause demandpulse_forecast_pipeline
docker compose exec airflow-scheduler airflow dags trigger demandpulse_forecast_pipeline
```
 
| Service | URL |
|---|---|
| Airflow | http://localhost:8080 |
| Grafana | http://localhost:3000 |
| API | http://localhost:8001/docs |
| Prometheus | http://localhost:9090 |
 
To rebuild the forecast history used for the accuracy dashboard, run `bash scripts/replay.sh`, wait for the runs to finish, then trigger one normal run so the latest forecast is the last one written.
 
Run the tests with `python -m pytest`. They need Java 17 for the Spark tests.
 
## Limitations and next steps
 
- Everything runs locally with Docker Compose. An AWS deployment would replace the login-based credentials with an IAM role and give Grafana a read-only database user.
- The pipeline is triggered manually. Turning on a weekly schedule is the next step.
- Grafana alert rules are not provisioned yet. The alert conditions are implemented as a SQL view (`monitoring_status`).
- Model improvements are open: the forecast error is dominated by noise and a few bulk orders, so gains probably need better handling of bulk orders or hierarchical forecasting, not a bigger model.
 