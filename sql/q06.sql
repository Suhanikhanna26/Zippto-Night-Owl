-- Question 6: What is the contribution margin per order for night and for day orders since launch?
-- Definition:
--   Net revenue = 0.22 * (GMV - discount) + delivery_fee
--   Contribution margin = net revenue - rider_cost (by IST hour) - packaging (Rs 7) - night store cost
--   Night store cost = Rs 2,300 * night-enabled stores * nights since launch (16 * 56 * 2,300 = Rs 2,060,800),
--                      spread over that city's night orders (including store-nights with zero orders).
-- Assumptions: Cleaned delivered orders >= 2026-09-28 00:00:00 IST; refunds NOT subtracted in baseline Q6 (checked in Step 3 sensitivity).

WITH RECURSIVE
params AS (
    SELECT
        0.22 AS gm_rate,
        7.0 AS packaging_cost,
        2300.0 AS night_store_cost_per_night,
        date('2026-09-28') AS launch_date,
        date('2026-11-22') AS end_date
),
night_calendar(night_date) AS (
    SELECT launch_date FROM params
    UNION ALL
    SELECT date(night_date, '+1 day')
    FROM night_calendar, params
    WHERE night_date < params.end_date
),
store_nights AS (
    SELECT
        s.store_id,
        s.city,
        c.night_date
    FROM stores s
    CROSS JOIN night_calendar c
    WHERE s.night_enabled = 1
),
city_night_fixed_cost AS (
    SELECT
        sn.city,
        COUNT(*) AS store_nights,
        COUNT(*) * p.night_store_cost_per_night AS total_night_store_cost
    FROM store_nights sn
    CROSS JOIN params p
    GROUP BY sn.city
),
city_night_orders AS (
    SELECT
        city,
        COUNT(*) AS night_orders
    FROM orders_delivered
    WHERE created_at_ist >= '2026-09-28 00:00:00'
      AND CAST(strftime('%H', created_at_ist) AS INTEGER) BETWEEN 0 AND 3
    GROUP BY city
),
orders_econ AS (
    SELECT
        o.order_id,
        o.city,
        CASE
            WHEN CAST(strftime('%H', o.created_at_ist) AS INTEGER) BETWEEN 0 AND 3 THEN 'night'
            ELSE 'day'
        END AS day_part,
        o.gmv,
        o.discount,
        o.delivery_fee,
        p.gm_rate * (o.gmv - o.discount) AS goods_gross_profit,
        p.gm_rate * (o.gmv - o.discount) + o.delivery_fee AS net_revenue,
        rc.rider_cost_per_order AS rider_cost,
        p.packaging_cost,
        CASE
            WHEN CAST(strftime('%H', o.created_at_ist) AS INTEGER) BETWEEN 0 AND 3
                THEN cf.total_night_store_cost / cno.night_orders
            ELSE 0.0
        END AS night_store_cost
    FROM orders_delivered o
    CROSS JOIN params p
    JOIN cost_rider_by_hour rc
        ON CAST(strftime('%H', o.created_at_ist) AS INTEGER) = rc.hour
    LEFT JOIN city_night_fixed_cost cf
        ON o.city = cf.city
    LEFT JOIN city_night_orders cno
        ON o.city = cno.city
    WHERE o.created_at_ist >= '2026-09-28 00:00:00'
)
SELECT
    day_part,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS avg_gmv,
    ROUND(AVG(discount), 2) AS avg_discount,
    ROUND(AVG(goods_gross_profit), 2) AS avg_goods_gp_22pct,
    ROUND(AVG(delivery_fee), 2) AS avg_delivery_fee,
    ROUND(AVG(net_revenue), 2) AS avg_net_revenue,
    ROUND(AVG(rider_cost), 2) AS avg_rider_cost,
    ROUND(AVG(packaging_cost), 2) AS avg_packaging_cost,
    ROUND(AVG(night_store_cost), 2) AS avg_night_store_cost,
    ROUND(AVG(net_revenue - rider_cost - packaging_cost - night_store_cost), 4) AS cm_per_order_inr,
    ROUND(SUM(night_store_cost), 2) AS total_night_store_cost_inr,
    ROUND(SUM(net_revenue - rider_cost - packaging_cost - night_store_cost), 2) AS total_cm_inr
FROM orders_econ
GROUP BY day_part
ORDER BY day_part DESC;
