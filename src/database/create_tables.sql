
CREATE TABLE IF NOT EXISTS stg_sales (
    transaction_id VARCHAR(20) PRIMARY KEY,
    order_date DATE NOT NULL,
    store_id VARCHAR(20) NOT NULL,
    product_id VARCHAR(20) NOT NULL,
    sales_amount NUMERIC(12, 2) NOT NULL,
    day_of_week SMALLINT,
    sales_category VARCHAR(30) NOT NULL,
    year SMALLINT NOT NULL,
    month SMALLINT NOT NULL
);
