{{ config(materialized='table') }}

select
    stock_code,
    count(*)             as weeks_evaluated,
    sum(actual_units)    as actual_units,
    sum(forecast_units)  as forecast_units,
    round(sum(abs_error) / nullif(sum(actual_units), 0), 4) as wape,
    round(sum(error)     / nullif(sum(actual_units), 0), 4) as bias
from {{ ref('fct_forecast_vs_actual') }}
group by stock_code