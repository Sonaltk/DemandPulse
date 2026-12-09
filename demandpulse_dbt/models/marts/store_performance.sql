
SELECT
    store_id,
    SUM(sales_amount) AS total_revenue,
    COUNT(DISTINCT transaction_id) AS total_transactions,
    ROUND(AVG(sales_amount), 2) AS average_transaction_value,
    COUNT(DISTINCT product_id) AS unique_products,
    MIN(sales_amount) AS minimum_sale,
    MAX(sales_amount) AS maximum_sale

FROM {{ ref('fct_sales') }}

GROUP BY store_id
