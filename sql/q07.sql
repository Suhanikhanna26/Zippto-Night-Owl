-- Question 7: Which city has the most negative contribution margin per night order?
-- Definition: Night orders since launch (created_at_ist >= '2026-09-28 00:00:00', hours 00:00-03:59 IST).
--   City night store cost = Rs 2,300 * city night-enabled stores (4) * 56 nights = Rs 515,200 per city,
--   spread over that city's delivered night orders.
-- Assumptions: Same formula and baseline (excl. refunds) as Q6.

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
city_night_fixed_cost AS (
    SELECT
        s.city,
        COUNT(*) AS store_nights,
        COUNT(*) * p.night_store_cost_per_night AS total_night_store_cost
    FROM stores s
    CROSS JOIN night_calendar c
    CROSS JOIN params p
    WHERE s.night_enabled = 1
    GROUP BY s.city
),
city_night_metrics AS (
    SELECT
        o.city,
        COUNT(*) AS night_orders,
        AVG(p.gm_rate * (o.gmv - o.discount) + o.delivery_fee) AS avg_net_rev,
        AVG(rc.rider_cost_per_order) AS avg_rider_cost,
        AVG(p.packaging_cost) AS avg_packaging_cost,
        cf.total_night_store_cost,
        cf.total_night_store_cost / COUNT(*) AS avg_night_store_cost
    FROM orders_delivered o
    CROSS JOIN params p
    JOIN cost_rider_by_hour rc
        ON CAST(strftime('%H', o.created_at_ist) AS INTEGER) = rc.hour
    JOIN city_night_fixed_cost cf
        ON o.city = cf.city
    WHERE o.created_at_ist >= '2026-09-28 00:00:00'
      AND CAST(strftime('%H', o.created_at_ist) AS INTEGER) BETWEEN 0 AND 3
    GROUP BY o.city
)
SELECT
    city,
    night_orders,
    ROUND(avg_net_rev, 2) AS avg_net_revenue,
    ROUND(avg_rider_cost, 2) AS avg_rider_cost,
    ROUND(avg_packaging_cost, 2) AS avg_packaging_cost,
    ROUND(avg_night_store_cost, 2) AS avg_night_store_cost,
    ROUND(total_night_store_cost, 2) AS total_city_store_cost,
    ROUND(avg_net_rev - avg_rider_cost - avg_packaging_cost - avg_night_store_cost, 4) AS cm_per_night_order_inr
FROM city_night_metrics
ORDER BY cm_per_night_order_inr ASC;
