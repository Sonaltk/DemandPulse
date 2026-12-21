from prometheus_fastapi_instrumentator import Instrumentator
from datetime import date, datetime
from decimal import Decimal

from fastapi import FastAPI, HTTPException, Query

from api.db import query



app = FastAPI(title="DemandPulse API", version="0.2.0")
Instrumentator(excluded_handlers=["/metrics"]).instrument(app).expose(
    app, endpoint="/metrics", include_in_schema=False
)

FORECAST_COLS = "stock_code, forecast_week, data_through, forecast_units, model_units, baseline_units"


def clean(row: dict) -> dict:
    """Make database values JSON-friendly."""
    out = {}
    for key, value in row.items():
        if isinstance(value, Decimal):
            out[key] = float(value)
        elif isinstance(value, (date, datetime)):
            out[key] = str(value)
        else:
            out[key] = value
    return out


@app.get("/health")
def health():
    try:
        query("SELECT 1")
    except Exception:
        raise HTTPException(status_code=503, detail="database unavailable")
    return {"status": "ok"}


@app.get("/model-info")
def model_info():
    rows = query(
        "SELECT run_id, data_through, forecast_week, skus, total_forecast_units, finished_at "
        "FROM pipeline_runs ORDER BY data_through DESC, finished_at DESC LIMIT 1"
    )
    if not rows:
        raise HTTPException(status_code=404, detail="no pipeline run found")
    info = clean(rows[0])
    info["method"] = "50/50 blend of LightGBM (tweedie) and 8-week average"
    return info


@app.get("/forecast/{stock_code}")
def get_forecast(stock_code: str):
    code = stock_code.upper()
    rows = query(
        f"SELECT {FORECAST_COLS} FROM forecasts WHERE stock_code = %s "
        "ORDER BY data_through DESC LIMIT 1",
        (code,),
    )
    if not rows:
        raise HTTPException(status_code=404, detail=f"No forecast for SKU {code}")
    return clean(rows[0])


@app.get("/forecast")
def top_forecasts(top: int = Query(10, ge=1, le=100)):
    rows = query(
        f"SELECT {FORECAST_COLS} FROM forecasts "
        "WHERE data_through = (SELECT MAX(data_through) FROM forecasts) "
        "ORDER BY forecast_units DESC LIMIT %s",
        (top,),
    )
    return [clean(r) for r in rows]