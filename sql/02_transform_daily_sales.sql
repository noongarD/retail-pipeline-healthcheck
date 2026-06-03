INSERT INTO mart_daily_sales (
    run_id,
    order_date,
    country,
    category,
    total_orders,
    total_items,
    gross_revenue,
    delivered_orders
)
SELECT
    :run_id AS run_id,
    f.order_date,
    c.country,
    p.category,
    COUNT(DISTINCT f.order_id) AS total_orders,
    SUM(f.quantity) AS total_items,
    ROUND(SUM(f.gross_amount), 2) AS gross_revenue,
    SUM(CASE WHEN f.status = 'delivered' THEN 1 ELSE 0 END) AS delivered_orders
FROM fact_orders AS f
JOIN raw_customers AS c
    ON f.customer_id = c.customer_id
JOIN raw_products AS p
    ON f.product_id = p.product_id
WHERE f.run_id = :run_id
GROUP BY
    f.order_date,
    c.country,
    p.category
ORDER BY
    f.order_date,
    c.country,
    p.category;
