-- Step 3.4: Sensitivity analysis (night orders since launch, Rs 2,060,800 total night store cost)
-- Covers: (a) refunds at 22% lost GP, (b) rider cost Rs 58 vs Rs 34, (c) fee Rs 25 (control) vs Rs 0 (free_delivery)

WITH params AS (SELECT 0.22 AS gm_rate, 7.0 AS pkg_cost, 2300.0 * 16 * 56 AS total_night_fc),
refunds_by_parent AS (
    SELECT parent_order_id, SUM(-refund_gmv_neg) AS refunded_gmv
    FROM refunds_clean
    GROUP BY parent_order_id
),
night_base AS (
    SELECT
        o.order_id,
        o.city,
        o.store_id,
        o.order_date_ist,
        CAST(strftime('%H', o.created_at_ist) AS INTEGER) AS hour_ist,
        o.experiment_group,
        o.gmv,
        o.discount,
        o.delivery_fee,
        COALESCE(r.refunded_gmv, 0.0) AS refunded_gmv,
        p.gm_rate * (o.gmv - o.discount) + o.delivery_fee AS net_rev,
        rc.rider_cost_per_order AS rider_cost,
        p.pkg_cost,
        p.total_night_fc
    FROM orders_delivered o
    CROSS JOIN params p
    JOIN cost_rider_by_hour rc ON CAST(strftime('%H', o.created_at_ist) AS INTEGER) = rc.hour
    LEFT JOIN refunds_by_parent r ON o.order_id = r.parent_order_id
    WHERE o.created_at_ist >= '2026-09-28 00:00:00'
      AND CAST(strftime('%H', o.created_at_ist) AS INTEGER) BETWEEN 0 AND 3
)
SELECT '1_baseline_excl_refunds' AS scenario,
    COUNT(*) AS orders,
    ROUND(AVG(net_rev - rider_cost - pkg_cost), 2) AS var_cm_per_order,
    ROUND(MAX(total_night_fc) / COUNT(*), 2) AS fixed_per_order,
    ROUND((SUM(net_rev - rider_cost - pkg_cost) - MAX(total_night_fc)) / COUNT(*), 2) AS cm_per_order,
    ROUND(SUM(net_rev - rider_cost - pkg_cost) - MAX(total_night_fc), 2) AS total_cm_inr
FROM night_base
UNION ALL
SELECT '2_incl_refunds_22pct_gp',
    COUNT(*),
    ROUND(AVG(net_rev - 0.22 * refunded_gmv - rider_cost - pkg_cost), 2),
    ROUND(MAX(total_night_fc) / COUNT(*), 2),
    ROUND((SUM(net_rev - 0.22 * refunded_gmv - rider_cost - pkg_cost) - MAX(total_night_fc)) / COUNT(*), 2),
    ROUND(SUM(net_rev - 0.22 * refunded_gmv - rider_cost - pkg_cost) - MAX(total_night_fc), 2)
FROM night_base
UNION ALL
SELECT '3_incl_refunds_100pct_gmv',
    COUNT(*),
    ROUND(AVG(net_rev - refunded_gmv - rider_cost - pkg_cost), 2),
    ROUND(MAX(total_night_fc) / COUNT(*), 2),
    ROUND((SUM(net_rev - refunded_gmv - rider_cost - pkg_cost) - MAX(total_night_fc)) / COUNT(*), 2),
    ROUND(SUM(net_rev - refunded_gmv - rider_cost - pkg_cost) - MAX(total_night_fc), 2)
FROM night_base
UNION ALL
SELECT '4_rider_cost_day_rate_34',
    COUNT(*),
    ROUND(AVG(net_rev - 34.0 - pkg_cost), 2),
    ROUND(MAX(total_night_fc) / COUNT(*), 2),
    ROUND((SUM(net_rev - 34.0 - pkg_cost) - MAX(total_night_fc)) / COUNT(*), 2),
    ROUND(SUM(net_rev - 34.0 - pkg_cost) - MAX(total_night_fc), 2)
FROM night_base
UNION ALL
SELECT '5_all_orders_fee_25_fixed_vol',
    COUNT(*),
    ROUND(AVG(0.22 * (gmv - discount) + 25.0 - rider_cost - pkg_cost), 2),
    ROUND(MAX(total_night_fc) / COUNT(*), 2),
    ROUND((SUM(0.22 * (gmv - discount) + 25.0 - rider_cost - pkg_cost) - MAX(total_night_fc)) / COUNT(*), 2),
    ROUND(SUM(0.22 * (gmv - discount) + 25.0 - rider_cost - pkg_cost) - MAX(total_night_fc), 2)
FROM night_base
UNION ALL
SELECT '6_all_orders_fee_0_fixed_vol',
    COUNT(*),
    ROUND(AVG(0.22 * (gmv - discount) + 0.0 - rider_cost - pkg_cost), 2),
    ROUND(MAX(total_night_fc) / COUNT(*), 2),
    ROUND((SUM(0.22 * (gmv - discount) + 0.0 - rider_cost - pkg_cost) - MAX(total_night_fc)) / COUNT(*), 2),
    ROUND(SUM(0.22 * (gmv - discount) + 0.0 - rider_cost - pkg_cost) - MAX(total_night_fc), 2)
FROM night_base;
