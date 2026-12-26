-- Question 9: What is the refund rate (refunded GMV as % of GMV) for night and for day orders since launch?
-- Definition: SUM(refunded_gmv) / SUM(gross_gmv) * 100 for cleaned delivered orders placed >= 2026-09-28 00:00:00 IST.
-- Assumptions: Refunds are joined by parent_order_id (NOT refund timestamp), avoiding the 4,303 night/day boundary flips and 33 cross-launch refunds caused by the 6h refund lag.

WITH refunds_by_parent AS (
    SELECT
        parent_order_id,
        SUM(-refund_gmv_neg) AS refunded_gmv
    FROM refunds_clean
    GROUP BY parent_order_id
)
SELECT
    CASE
        WHEN CAST(strftime('%H', o.created_at_ist) AS INTEGER) BETWEEN 0 AND 3 THEN 'night'
        ELSE 'day'
    END AS day_part,
    COUNT(*) AS orders,
    SUM(CASE WHEN COALESCE(r.refunded_gmv, 0.0) > 0 THEN 1 ELSE 0 END) AS refunded_orders,
    ROUND(SUM(o.gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(COALESCE(r.refunded_gmv, 0.0)), 2) AS refunded_gmv_inr,
    ROUND(100.0 * SUM(COALESCE(r.refunded_gmv, 0.0)) / SUM(o.gmv), 4) AS refund_rate_gmv_pct,
    ROUND(100.0 * SUM(CASE WHEN COALESCE(r.refunded_gmv, 0.0) > 0 THEN 1 ELSE 0 END) / COUNT(*), 4) AS refund_rate_order_pct
FROM orders_delivered o
LEFT JOIN refunds_by_parent r
    ON o.order_id = r.parent_order_id
WHERE o.created_at_ist >= '2026-09-28 00:00:00'
GROUP BY day_part
ORDER BY day_part DESC;
