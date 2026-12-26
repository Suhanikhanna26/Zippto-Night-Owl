-- Part A.4: Fair on-time comparison on common yardsticks (<=10 min and <=15 min)
-- Since launch (2026-09-28 to 2026-11-22 IST), cleaned delivered orders.

SELECT
    CASE WHEN is_night = 1 THEN 'night' ELSE 'day' END AS day_part,
    COUNT(*) AS orders,
    ROUND(AVG(promised_minutes), 2) AS avg_promised_min,
    ROUND(AVG(delivered_minutes), 2) AS mean_delivered_min,
    ROUND(100.0 * SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) / COUNT(*), 2) AS sla_on_time_pct,
    ROUND(100.0 * SUM(CASE WHEN delivered_minutes <= 10 THEN 1 ELSE 0 END) / COUNT(*), 2) AS within_10min_pct,
    ROUND(100.0 * SUM(CASE WHEN delivered_minutes <= 15 THEN 1 ELSE 0 END) / COUNT(*), 2) AS within_15min_pct
FROM orders_delivered
WHERE since_launch = 1
GROUP BY day_part
ORDER BY day_part DESC;
