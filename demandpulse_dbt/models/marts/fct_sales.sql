
SELECT
    transaction_id,
    order_date,
    store_id,
    product_id,
    sales_amount,
    day_of_week,
    sales_category,
    year,
    month

FROM {{ source('sales', 'stg_sales') }}
