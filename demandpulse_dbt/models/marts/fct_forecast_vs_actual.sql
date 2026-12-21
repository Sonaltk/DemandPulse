{{ config(materialized='table') }}

select
    f.stock_code,
    f.forecast_week,
    f.data_through,
    f.forecast_units,
    f.model_units,
    f.baseline_units,
    w.units as actual_units,
    f.forecast_units - w.units      as error,
    abs(f.forecast_units - w.units) as abs_error
from {{ ref('stg_forecasts') }} f
join {{ ref('stg_weekly_demand') }} w
  on w.stock_code = f.stock_code and w.week_start = f.forecast_week