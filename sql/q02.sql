-- Question 2: What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.
-- Definition: Since launch = created_at_ist >= '2026-09-28 00:00:00' IST; net GMV = gross GMV minus refunded GMV.
-- Assumptions: Refunds are joined by parent_order_id (NOT refund timestamp) so the 33 pre-launch orders refunded post-launch are excluded.

WITH refunds_by_parent AS (
    SELECT
        parent_order_id,
        SUM(-refund_gmv_neg) AS refunded_gmv
    FROM refunds_clean
    GROUP BY parent_order_id
)
SELECT
    RANK() OVER (ORDER BY SUM(o.gmv - COALESCE(r.refunded_gmv, 0.0)) DESC) AS city_rank,
    o.city,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(o.gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(COALESCE(r.refunded_gmv, 0.0)), 2) AS refunded_gmv_inr,
    ROUND(SUM(o.gmv - COALESCE(r.refunded_gmv, 0.0)), 2) AS net_gmv_inr,
    ROUND(SUM(o.gmv - COALESCE(r.refunded_gmv, 0.0)) / 10000000.0, 4) AS net_gmv_crore
FROM orders_delivered o
LEFT JOIN refunds_by_parent r
    ON o.order_id = r.parent_order_id
WHERE o.created_at_ist >= '2026-09-28 00:00:00'
GROUP BY o.city
ORDER BY net_gmv_inr DESC;
