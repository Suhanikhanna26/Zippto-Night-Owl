-- Question 3: What share of orders since launch are night orders (%)?
-- Definition: Night = placed 00:00-03:59 IST (hour 0, 1, 2, 3); since launch = created_at_ist >= '2026-09-28 00:00:00' IST.
-- Assumptions: Cleaned delivered orders only; hours 04:00-05:59 IST have zero orders in the dataset.

SELECT
    COUNT(*) AS total_orders_since_launch,
    SUM(CASE WHEN CAST(strftime('%H', created_at_ist) AS INTEGER) BETWEEN 0 AND 3 THEN 1 ELSE 0 END) AS night_orders,
    SUM(CASE WHEN CAST(strftime('%H', created_at_ist) AS INTEGER) NOT BETWEEN 0 AND 3 THEN 1 ELSE 0 END) AS day_orders,
    ROUND(
        100.0 * SUM(CASE WHEN CAST(strftime('%H', created_at_ist) AS INTEGER) BETWEEN 0 AND 3 THEN 1 ELSE 0 END) / COUNT(*),
        4
    ) AS night_order_share_pct
FROM orders_delivered
WHERE created_at_ist >= '2026-09-28 00:00:00';
