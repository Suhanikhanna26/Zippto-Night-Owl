-- Step 4: User-level experiment outcomes (all 42,000 assigned users in experiment_assignment)
-- Reconciles to Q12: free_delivery = 15,754 night orders, control = 13,589 night orders.

WITH params AS (SELECT 0.22 AS gm_rate, 7.0 AS pkg_cost),
pre_orders AS (
    SELECT
        customer_id,
        COUNT(*) AS pre_orders,
        SUM(gmv) AS pre_gmv,
        SUM(CASE WHEN is_night = 0 THEN 1 ELSE 0 END) AS pre_day_orders
    FROM orders_delivered
    WHERE since_launch = 0
    GROUP BY customer_id
),
post_orders AS (
    SELECT
        o.customer_id,
        SUM(CASE WHEN o.is_night = 1 THEN 1 ELSE 0 END) AS night_orders,
        SUM(CASE WHEN o.is_night = 1 THEN o.gmv ELSE 0 END) AS night_gmv,
        SUM(CASE WHEN o.is_night = 1 THEN o.discount ELSE 0 END) AS night_discount,
        SUM(CASE WHEN o.is_night = 1 THEN o.delivery_fee ELSE 0 END) AS night_fee,
        SUM(CASE WHEN o.is_night = 1 THEN o.refund_gmv ELSE 0 END) AS night_refund_gmv,
        SUM(CASE WHEN o.is_night = 1
            THEN p.gm_rate * (o.gmv - o.discount) + o.delivery_fee - rc.rider_cost_per_order - p.pkg_cost
            ELSE 0.0 END) AS night_var_cm,
        SUM(CASE WHEN o.is_night = 0 THEN 1 ELSE 0 END) AS day_orders,
        SUM(CASE WHEN o.is_night = 0 THEN o.gmv ELSE 0 END) AS day_gmv,
        SUM(CASE WHEN o.is_night = 0
            THEN p.gm_rate * (o.gmv - o.discount) + o.delivery_fee - rc.rider_cost_per_order - p.pkg_cost
            ELSE 0.0 END) AS day_var_cm
    FROM orders_delivered o
    CROSS JOIN params p
    JOIN cost_rider_by_hour rc ON o.hour_ist = rc.hour
    WHERE o.since_launch = 1
    GROUP BY o.customer_id
)
SELECT
    ea.customer_id,
    ea.experiment_group,
    ea.assigned_at,
    c.city,
    c.signup_date,
    CAST(julianday('2026-09-28') - julianday(c.signup_date) AS REAL) AS tenure_days,
    COALESCE(pre.pre_orders, 0) AS pre_orders,
    COALESCE(pre.pre_gmv, 0.0) AS pre_gmv,
    COALESCE(pre.pre_day_orders, 0) AS pre_day_orders,
    COALESCE(post.night_orders, 0) AS night_orders,
    COALESCE(post.night_gmv, 0.0) AS night_gmv,
    COALESCE(post.night_discount, 0.0) AS night_discount,
    COALESCE(post.night_fee, 0.0) AS night_fee,
    COALESCE(post.night_refund_gmv, 0.0) AS night_refund_gmv,
    COALESCE(post.night_var_cm, 0.0) AS night_var_cm,
    COALESCE(post.day_orders, 0) AS day_orders,
    COALESCE(post.day_gmv, 0.0) AS day_gmv,
    COALESCE(post.day_var_cm, 0.0) AS day_var_cm
FROM experiment_assignment ea
JOIN customers c ON ea.customer_id = c.customer_id
LEFT JOIN pre_orders pre ON ea.customer_id = pre.customer_id
LEFT JOIN post_orders post ON ea.customer_id = post.customer_id;
