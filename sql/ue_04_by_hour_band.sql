-- Step 3.1d: Margin waterfall — By Hour Band
-- Bands: night (00-04), morning (06-11), afternoon (12-17), evening (18-21), late (22-23)

WITH RECURSIVE
params AS (SELECT 0.22 AS gm_rate, 7.0 AS pkg_cost, 2300.0 AS store_cost_night, date('2026-09-28') AS d0, date('2026-11-22') AS d1),
cal(d) AS (SELECT d0 FROM params UNION ALL SELECT date(d, '+1 day') FROM cal, params WHERE d < params.d1),
city_fc AS (
    SELECT s.city, COUNT(*) * p.store_cost_night AS fixed_cost
    FROM stores s CROSS JOIN cal c CROSS JOIN params p WHERE s.night_enabled = 1 GROUP BY s.city
),
city_no AS (
    SELECT city, COUNT(*) AS n_orders FROM orders_delivered
    WHERE created_at_ist >= '2026-09-28 00:00:00' AND CAST(strftime('%H', created_at_ist) AS INTEGER) BETWEEN 0 AND 3
    GROUP BY city
),
base AS (
    SELECT
        CASE
            WHEN CAST(strftime('%H', o.created_at_ist) AS INTEGER) BETWEEN 0 AND 3 THEN 'night (00-04)'
            WHEN CAST(strftime('%H', o.created_at_ist) AS INTEGER) BETWEEN 6 AND 11 THEN 'morning (06-11)'
            WHEN CAST(strftime('%H', o.created_at_ist) AS INTEGER) BETWEEN 12 AND 17 THEN 'afternoon (12-17)'
            WHEN CAST(strftime('%H', o.created_at_ist) AS INTEGER) BETWEEN 18 AND 21 THEN 'evening (18-21)'
            ELSE 'late (22-23)'
        END AS hour_band,
        CASE
            WHEN CAST(strftime('%H', o.created_at_ist) AS INTEGER) BETWEEN 0 AND 3 THEN 1
            WHEN CAST(strftime('%H', o.created_at_ist) AS INTEGER) BETWEEN 6 AND 11 THEN 2
            WHEN CAST(strftime('%H', o.created_at_ist) AS INTEGER) BETWEEN 12 AND 17 THEN 3
            WHEN CAST(strftime('%H', o.created_at_ist) AS INTEGER) BETWEEN 18 AND 21 THEN 4
            ELSE 5
        END AS band_order,
        o.gmv, o.discount, o.delivery_fee,
        p.gm_rate * (o.gmv - o.discount) AS goods_gp,
        p.gm_rate * (o.gmv - o.discount) + o.delivery_fee AS net_rev,
        rc.rider_cost_per_order AS rider_cost,
        p.pkg_cost,
        CASE WHEN CAST(strftime('%H', o.created_at_ist) AS INTEGER) BETWEEN 0 AND 3 THEN cf.fixed_cost / cno.n_orders ELSE 0.0 END AS night_store_cost
    FROM orders_delivered o
    CROSS JOIN params p
    JOIN cost_rider_by_hour rc ON CAST(strftime('%H', o.created_at_ist) AS INTEGER) = rc.hour
    LEFT JOIN city_fc cf ON o.city = cf.city
    LEFT JOIN city_no cno ON o.city = cno.city
    WHERE o.created_at_ist >= '2026-09-28 00:00:00'
)
SELECT
    band_order,
    hour_band,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS avg_gmv,
    ROUND(AVG(discount), 2) AS avg_discount,
    ROUND(AVG(goods_gp), 2) AS avg_goods_gp,
    ROUND(AVG(delivery_fee), 2) AS avg_delivery_fee,
    ROUND(AVG(net_rev), 2) AS avg_net_revenue,
    ROUND(AVG(rider_cost), 2) AS avg_rider_cost,
    ROUND(AVG(pkg_cost), 2) AS avg_packaging_cost,
    ROUND(AVG(net_rev - rider_cost - pkg_cost), 4) AS variable_cm_per_order,
    ROUND(AVG(night_store_cost), 4) AS fixed_store_cost_per_order,
    ROUND(AVG(net_rev - rider_cost - pkg_cost - night_store_cost), 4) AS cm_per_order,
    ROUND(SUM(net_rev - rider_cost - pkg_cost - night_store_cost), 2) AS total_cm_inr
FROM base
GROUP BY band_order, hour_band
ORDER BY band_order;
