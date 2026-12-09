
SELECT
    order_date,

    SUM(sales_amount) AS total_revenue,

    COUNT(DISTINCT transaction_id) AS total_transactions,

    ROUND(AVG(sales_amount), 2) AS average_transaction_value,

    COUNT(DISTINCT store_id) AS unique_stores,

    COUNT(DISTINCT product_id) AS unique_products

FROM {{ ref('fct_sales') }}

GROUP BY order_date
