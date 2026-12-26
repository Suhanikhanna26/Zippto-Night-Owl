-- Question 5: What is the on-time % (delivered within the promised minutes) for night and for day orders since launch?
-- Definition: On-time = delivered_minutes <= promised_minutes; since launch = created_at_ist >= '2026-09-28 00:00:00' IST.
-- Assumptions: Cleaned delivered orders only (0 null delivered_minutes); night promise is 15 min, day promise is 10 min.

SELECT
    CASE
        WHEN CAST(strftime('%H', created_at_ist) AS INTEGER) BETWEEN 0 AND 3 THEN 'night'
        ELSE 'day'
    END AS day_part,
    COUNT(*) AS orders,
    SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) AS on_time_orders,
    ROUND(AVG(promised_minutes), 2) AS avg_promised_min,
    ROUND(AVG(delivered_minutes), 2) AS avg_delivered_min,
    ROUND(
        100.0 * SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) / COUNT(*),
        4
    ) AS on_time_pct
FROM orders_delivered
WHERE created_at_ist >= '2026-09-28 00:00:00'
GROUP BY day_part
ORDER BY day_part DESC;
