CREATE TABLE IF NOT EXISTS weekly_demand (
    stock_code  VARCHAR(20)    NOT NULL,
    week_start  DATE           NOT NULL,
    units       BIGINT         NOT NULL,
    revenue     NUMERIC(14, 2) NOT NULL,
    orders      INTEGER        NOT NULL,
    avg_price   NUMERIC(10, 2),
    PRIMARY KEY (stock_code, week_start)
);

CREATE TABLE IF NOT EXISTS forecasts (
    stock_code      VARCHAR(20)    NOT NULL,
    forecast_week   DATE           NOT NULL,
    data_through    DATE           NOT NULL,
    model_units     NUMERIC(12, 1) NOT NULL,
    baseline_units  NUMERIC(12, 1) NOT NULL,
    forecast_units  NUMERIC(12, 1) NOT NULL,
    run_id          TEXT           NOT NULL,
    created_at      TIMESTAMPTZ    NOT NULL DEFAULT now(),
    PRIMARY KEY (stock_code, forecast_week, data_through)
);
CREATE INDEX IF NOT EXISTS idx_forecasts_week ON forecasts (forecast_week);

CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id                TEXT PRIMARY KEY,
    finished_at           TIMESTAMPTZ    NOT NULL DEFAULT now(),
    as_of                 DATE,
    data_through          DATE           NOT NULL,
    forecast_week         DATE           NOT NULL,
    skus                  INTEGER        NOT NULL,
    total_forecast_units  NUMERIC(14, 1) NOT NULL
);

CREATE OR REPLACE VIEW forecast_accuracy AS
SELECT
    f.forecast_week,
    f.data_through,
    COUNT(*)                                                                      AS skus,
    SUM(w.units)                                                                  AS actual_units,
    SUM(f.forecast_units)                                                         AS forecast_units,
    ROUND(SUM(ABS(w.units - f.forecast_units)) / NULLIF(SUM(w.units), 0), 4)      AS wape,
    ROUND((SUM(f.forecast_units) - SUM(w.units)) / NULLIF(SUM(w.units), 0), 4)    AS bias,
    ROUND(SUM(ABS(w.units - f.baseline_units)) / NULLIF(SUM(w.units), 0), 4)      AS baseline_wape,
    ROUND(SUM(ABS(w.units - f.model_units)) / NULLIF(SUM(w.units), 0), 4)         AS model_wape
FROM forecasts f
JOIN weekly_demand w
  ON w.stock_code = f.stock_code AND w.week_start = f.forecast_week
GROUP BY f.forecast_week, f.data_through;

CREATE TABLE IF NOT EXISTS drift_metrics (
    data_through  DATE           NOT NULL,
    feature       TEXT           NOT NULL,
    psi           NUMERIC(8, 4)  NOT NULL,
    ks_stat       NUMERIC(8, 4)  NOT NULL,
    status        TEXT           NOT NULL,
    n_reference   INTEGER        NOT NULL,
    n_current     INTEGER        NOT NULL,
    run_id        TEXT           NOT NULL,
    created_at    TIMESTAMPTZ    NOT NULL DEFAULT now(),
    PRIMARY KEY (data_through, feature)
);

CREATE OR REPLACE VIEW monitoring_status AS
WITH perf AS (
    SELECT wape > baseline_wape AS worse
    FROM forecast_accuracy
    ORDER BY forecast_week DESC
    LIMIT 3
),
latest AS (
    SELECT DISTINCT data_through FROM drift_metrics
    ORDER BY data_through DESC
    LIMIT 2
),
sustained AS (
    SELECT feature FROM drift_metrics
    WHERE status <> 'ok' AND data_through IN (SELECT data_through FROM latest)
    GROUP BY feature
    HAVING COUNT(*) = 2
)
SELECT
    (SELECT COUNT(*) = 3 AND bool_and(worse) FROM perf)               AS blend_worse_than_baseline,
    COALESCE((SELECT string_agg(feature, ', ') FROM sustained), '')   AS sustained_drift;