select stock_code, forecast_week, data_through,
       forecast_units, model_units, baseline_units
from {{ source('demandpulse', 'forecasts') }}