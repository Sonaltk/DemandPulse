{{ config(materialized='table') }}

select
    week_start,
    sum(units)                          as units,
    round(sum(revenue), 2)              as revenue,
    count(*) filter (where units > 0)   as active_skus
from {{ ref('stg_weekly_demand') }}
group by week_start