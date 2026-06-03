-- Przydatne zapytania SQL do ręcznego debugowania.

-- Najnowsze uruchomienia pipeline'u
SELECT *
FROM pipeline_runs
ORDER BY started_at DESC
LIMIT 10;

-- Nieudane kontrole jakości dla najnowszego runu
SELECT qr.*
FROM quality_results AS qr
JOIN (
    SELECT run_id
    FROM pipeline_runs
    ORDER BY started_at DESC
    LIMIT 1
) AS latest
    ON qr.run_id = latest.run_id
WHERE qr.passed = 0
ORDER BY qr.severity, qr.check_name;

-- Rekordy w kwarantannie dla najnowszego runu
SELECT q.*
FROM quarantined_orders AS q
JOIN (
    SELECT run_id
    FROM pipeline_runs
    ORDER BY started_at DESC
    LIMIT 1
) AS latest
    ON q.run_id = latest.run_id
ORDER BY q.reason, q.order_id;

-- Dzienny mart sprzedażowy dla najnowszego runu
SELECT m.*
FROM mart_daily_sales AS m
JOIN (
    SELECT run_id
    FROM pipeline_runs
    ORDER BY started_at DESC
    LIMIT 1
) AS latest
    ON m.run_id = latest.run_id
ORDER BY m.order_date, m.country, m.category;
