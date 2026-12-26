-- Question 4: What is the average order value (GMV) of night orders and of day orders since launch?
-- Definition: AOV = AVG(gross GMV) on cleaned delivered orders placed on or after 2026-09-28 00:00:00 IST.
-- Assumptions: Gross GMV (before refunds and discounts) per question wording; night = hours 00:00-03:59 IST.

SELECT
    CASE
        WHEN CAST(strftime('%H', created_at_ist) AS INTEGER) BETWEEN 0 AND 3 THEN 'night'
        ELSE 'day'
    END AS day_part,
    COUNT(*) AS orders,
    ROUND(SUM(gmv), 2) AS total_gmv_inr,
    ROUND(AVG(gmv), 4) AS aov_gmv_inr
FROM orders_delivered
WHERE created_at_ist >= '2026-09-28 00:00:00'
GROUP BY day_part
ORDER BY day_part DESC;
