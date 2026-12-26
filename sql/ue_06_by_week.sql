-- Step 3.5: Night margin by launch week (Weeks 1-8 since 2026-09-28 IST)
-- Fixed cost per week = 16 stores * 7 nights * Rs 2,300 = Rs 257,600 / week.

WITH params AS (SELECT 0.22 AS gm_rate, 7.0 AS pkg_cost, 2300.0 * 16 * 7 AS weekly_fixed_cost),
weekly AS (
    SELECT
        o.launch_week_num AS week_since_launch,
        MIN(o.order_date_ist) AS week_start,
        MAX(o.order_date_ist) AS week_end,
        COUNT(*) AS night_orders,
        ROUND(COUNT(*) / (16.0 * 7.0), 2) AS orders_per_store_night,
        ROUND(AVG(o.gmv), 2) AS avg_gmv,
        ROUND(AVG(o.delivery_fee), 2) AS avg_delivery_fee,
        AVG(p.gm_rate * (o.gmv - o.discount) + o.delivery_fee - rc.rider_cost_per_order - p.pkg_cost) AS var_cm_per_order,
        p.weekly_fixed_cost
    FROM orders_delivered o
    CROSS JOIN params p
    JOIN cost_rider_by_hour rc ON CAST(strftime('%H', o.created_at_ist) AS INTEGER) = rc.hour
    WHERE o.created_at_ist >= '2026-09-28 00:00:00'
      AND CAST(strftime('%H', o.created_at_ist) AS INTEGER) BETWEEN 0 AND 3
    GROUP BY o.launch_week_num
)
SELECT
    week_since_launch,
    week_start,
    week_end,
    night_orders,
    orders_per_store_night,
    avg_gmv,
    avg_delivery_fee,
    ROUND(var_cm_per_order, 2) AS var_cm_per_order,
    ROUND(weekly_fixed_cost / night_orders, 2) AS fixed_cost_per_order,
    ROUND(var_cm_per_order - weekly_fixed_cost / night_orders, 2) AS cm_per_order,
    ROUND(var_cm_per_order * night_orders - weekly_fixed_cost, 2) AS total_cm_inr
FROM weekly
ORDER BY week_since_launch;
