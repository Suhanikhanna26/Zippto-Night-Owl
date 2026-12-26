-- Step 3.2: Night store-level margin (16 night-enabled stores, Rs 2,300 * 56 nights = Rs 128,800 per store)
-- Checks whether ANY individual store is night margin-positive.

WITH RECURSIVE
params AS (SELECT 0.22 AS gm_rate, 7.0 AS pkg_cost, 2300.0 AS store_cost_night, 56 AS nights),
store_night_orders AS (
    SELECT
        o.store_id,
        o.city,
        COUNT(*) AS night_orders,
        AVG(o.gmv) AS avg_gmv,
        AVG(p.gm_rate * (o.gmv - o.discount) + o.delivery_fee) AS avg_net_rev,
        AVG(rc.rider_cost_per_order) AS avg_rider_cost,
        AVG(p.pkg_cost) AS avg_pkg_cost,
        AVG(p.gm_rate * (o.gmv - o.discount) + o.delivery_fee - rc.rider_cost_per_order - p.pkg_cost) AS var_cm_per_order,
        p.store_cost_night * p.nights AS total_store_fixed_cost
    FROM orders_delivered o
    CROSS JOIN params p
    JOIN cost_rider_by_hour rc ON CAST(strftime('%H', o.created_at_ist) AS INTEGER) = rc.hour
    WHERE o.created_at_ist >= '2026-09-28 00:00:00'
      AND CAST(strftime('%H', o.created_at_ist) AS INTEGER) BETWEEN 0 AND 3
    GROUP BY o.store_id, o.city
)
SELECT
    store_id,
    city,
    night_orders,
    ROUND(night_orders / 56.0, 2) AS orders_per_store_night,
    ROUND(avg_gmv, 2) AS avg_gmv,
    ROUND(var_cm_per_order, 2) AS var_cm_per_order,
    ROUND(total_store_fixed_cost / night_orders, 2) AS fixed_cost_per_order,
    ROUND(var_cm_per_order - total_store_fixed_cost / night_orders, 2) AS cm_per_order,
    ROUND(var_cm_per_order * night_orders - total_store_fixed_cost, 2) AS total_cm_inr
FROM store_night_orders
ORDER BY cm_per_order DESC;
