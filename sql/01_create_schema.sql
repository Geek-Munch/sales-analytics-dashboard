SET search_path TO retail_sales, public;

CREATE TABLE IF NOT EXISTS retail_sales.dim_stores (
    store_id      VARCHAR(20) PRIMARY KEY,
    store_name    VARCHAR(100) NOT NULL,
    region        VARCHAR(50) NOT NULL,
    channel       VARCHAR(30) NOT NULL
);

CREATE TABLE IF NOT EXISTS retail_sales.dim_products (
    product_id    VARCHAR(20) PRIMARY KEY,
    product_name  VARCHAR(120) NOT NULL,
    category      VARCHAR(50) NOT NULL,
    unit_cost     NUMERIC(12, 2) NOT NULL,
    unit_price    NUMERIC(12, 2) NOT NULL
);

CREATE TABLE IF NOT EXISTS retail_sales.dim_customers (
    customer_id   VARCHAR(20) PRIMARY KEY,
    customer_name VARCHAR(120) NOT NULL,
    segment       VARCHAR(30) NOT NULL,
    city          VARCHAR(50) NOT NULL
);

CREATE TABLE IF NOT EXISTS retail_sales.fact_sales (
    order_id        VARCHAR(30) PRIMARY KEY,
    order_date      DATE NOT NULL,
    ship_date       DATE NOT NULL,
    store_id        VARCHAR(20) NOT NULL REFERENCES retail_sales.dim_stores(store_id),
    customer_id     VARCHAR(20) NOT NULL REFERENCES retail_sales.dim_customers(customer_id),
    product_id      VARCHAR(20) NOT NULL REFERENCES retail_sales.dim_products(product_id),
    quantity        INTEGER NOT NULL CHECK (quantity > 0),
    gross_amount    NUMERIC(14, 2) NOT NULL,
    discount_amount NUMERIC(14, 2) NOT NULL DEFAULT 0,
    net_amount      NUMERIC(14, 2) NOT NULL,
    cogs            NUMERIC(14, 2) NOT NULL,
    profit          NUMERIC(14, 2) NOT NULL
);

CREATE TABLE IF NOT EXISTS retail_sales.fact_returns (
    return_id     VARCHAR(30) PRIMARY KEY,
    order_id      VARCHAR(30) NOT NULL REFERENCES retail_sales.fact_sales(order_id),
    return_date   DATE NOT NULL,
    return_amount NUMERIC(14, 2) NOT NULL,
    reason        VARCHAR(80) NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_fact_sales_order_date ON retail_sales.fact_sales(order_date);
CREATE INDEX IF NOT EXISTS idx_fact_sales_store ON retail_sales.fact_sales(store_id);
CREATE INDEX IF NOT EXISTS idx_fact_sales_product ON retail_sales.fact_sales(product_id);
CREATE INDEX IF NOT EXISTS idx_fact_returns_order ON retail_sales.fact_returns(order_id);

CREATE OR REPLACE VIEW retail_sales.vw_sales_performance AS
SELECT
    s.order_id,
    s.order_date,
    s.ship_date,
    st.region,
    st.channel,
    st.store_name,
    c.segment,
    p.category,
    p.product_name,
    s.quantity,
    s.gross_amount,
    s.discount_amount,
    s.net_amount,
    COALESCE(r.return_amount, 0) AS return_amount,
    (s.net_amount - COALESCE(r.return_amount, 0)) AS realized_revenue,
    s.cogs,
    (s.net_amount - COALESCE(r.return_amount, 0) - s.cogs) AS gross_margin_after_returns
FROM retail_sales.fact_sales s
JOIN retail_sales.dim_stores st ON s.store_id = st.store_id
JOIN retail_sales.dim_customers c ON s.customer_id = c.customer_id
JOIN retail_sales.dim_products p ON s.product_id = p.product_id
LEFT JOIN retail_sales.fact_returns r ON s.order_id = r.order_id;

CREATE OR REPLACE VIEW retail_sales.vw_monthly_reconciliation AS
SELECT
    DATE_TRUNC('month', order_date)::DATE AS month_start,
    region,
    channel,
    COUNT(DISTINCT order_id) AS orders_count,
    SUM(gross_amount) AS total_gross,
    SUM(discount_amount) AS total_discounts,
    SUM(net_amount) AS total_net_sales,
    SUM(return_amount) AS total_returns,
    SUM(realized_revenue) AS total_realized_revenue,
    SUM(cogs) AS total_cogs,
    SUM(gross_margin_after_returns) AS total_gross_margin
FROM retail_sales.vw_sales_performance
GROUP BY 1, 2, 3
ORDER BY 1, 2, 3;