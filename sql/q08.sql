-- Question 8: What is the night repeat rate: of customers with at least one night order since launch, what % placed 2 or more?
-- Definition: Distinct customers with >= 2 delivered night orders (00:00-03:59 IST) since 2026-09-28 00:00:00 IST
--             divided by distinct customers with >= 1 delivered night order since launch.
-- Assumptions: Cleaned delivered orders only; counts multiple orders across the entire 8-week post-launch window.

WITH cust_night_orders AS (
    SELECT
        customer_id,
        COUNT(*) AS night_order_count
    FROM orders_delivered
    WHERE created_at_ist >= '2026-09-28 00:00:00'
      AND CAST(strftime('%H', created_at_ist) AS INTEGER) BETWEEN 0 AND 3
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers_1plus,
    SUM(CASE WHEN night_order_count >= 2 THEN 1 ELSE 0 END) AS repeat_customers_2plus,
    ROUND(
        100.0 * SUM(CASE WHEN night_order_count >= 2 THEN 1 ELSE 0 END) / COUNT(*),
        4
    ) AS night_repeat_rate_pct
FROM cust_night_orders;
