select stock_code, week_start, units, revenue, orders, avg_price
from {{ source('demandpulse', 'weekly_demand') }}