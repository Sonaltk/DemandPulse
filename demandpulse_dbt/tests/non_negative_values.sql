select stock_code, 'weekly_demand' as source_table
from {{ ref('stg_weekly_demand') }} where units < 0
union all
select stock_code, 'forecasts'
from {{ ref('stg_forecasts') }} where forecast_units < 0