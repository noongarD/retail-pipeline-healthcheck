CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id TEXT PRIMARY KEY,
    source_system TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL,
    rows_ingested INTEGER DEFAULT 0,
    rows_valid INTEGER DEFAULT 0,
    rows_quarantined INTEGER DEFAULT 0,
    failed_checks INTEGER DEFAULT 0,
    error_message TEXT
);

CREATE TABLE IF NOT EXISTS raw_customers (
    customer_id TEXT,
    full_name TEXT,
    country TEXT,
    signup_date TEXT
);

CREATE TABLE IF NOT EXISTS raw_products (
    product_id TEXT,
    product_name TEXT,
    category TEXT,
    unit_price TEXT
);

CREATE TABLE IF NOT EXISTS raw_orders (
    order_id TEXT,
    customer_id TEXT,
    product_id TEXT,
    order_timestamp TEXT,
    quantity TEXT,
    unit_price TEXT,
    status TEXT
);

CREATE TABLE IF NOT EXISTS quality_results (
    run_id TEXT NOT NULL,
    check_name TEXT NOT NULL,
    severity TEXT NOT NULL,
    passed INTEGER NOT NULL,
    value INTEGER NOT NULL,
    threshold INTEGER NOT NULL,
    details TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (run_id) REFERENCES pipeline_runs(run_id)
);

CREATE TABLE IF NOT EXISTS quarantined_orders (
    run_id TEXT NOT NULL,
    order_id TEXT,
    reason TEXT NOT NULL,
    customer_id TEXT,
    product_id TEXT,
    order_timestamp TEXT,
    quantity TEXT,
    unit_price TEXT,
    status TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (run_id) REFERENCES pipeline_runs(run_id)
);

CREATE TABLE IF NOT EXISTS fact_orders (
    run_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    product_id TEXT NOT NULL,
    order_date TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    gross_amount REAL NOT NULL,
    status TEXT NOT NULL,
    FOREIGN KEY (run_id) REFERENCES pipeline_runs(run_id)
);

CREATE TABLE IF NOT EXISTS mart_daily_sales (
    run_id TEXT NOT NULL,
    order_date TEXT NOT NULL,
    country TEXT NOT NULL,
    category TEXT NOT NULL,
    total_orders INTEGER NOT NULL,
    total_items INTEGER NOT NULL,
    gross_revenue REAL NOT NULL,
    delivered_orders INTEGER NOT NULL,
    FOREIGN KEY (run_id) REFERENCES pipeline_runs(run_id)
);
