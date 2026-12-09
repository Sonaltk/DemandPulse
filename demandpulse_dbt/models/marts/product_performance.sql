
SELECT
    product_id,

    SUM(sales_amount) AS total_revenue,

    COUNT(DISTINCT transaction_id) AS total_transactions,

    ROUND(AVG(sales_amount), 2) AS average_sales_amount,

    MIN(sales_amount) AS minimum_sale,

    MAX(sales_amount) AS maximum_sale

FROM {{ ref('fct_sales') }}

GROUP BY product_id
