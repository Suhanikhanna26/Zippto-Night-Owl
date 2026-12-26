-- Question 12: Experiment — how many night orders per assigned user did the free-delivery group
--              and the control group place since launch, and what is the % lift?
-- Definition: Intent-to-treat (ITT): denominator is ALL 42,000 assigned users in experiment_assignment (incl. 0-order users).
--             Numerator = delivered night orders (00:00-03:59 IST) placed >= 2026-09-28 00:00:00 IST.
-- Assumptions: Test orders (C_TEST_QA) are already excluded and not in experiment_assignment.

WITH user_night_orders AS (
    SELECT
        ea.customer_id,
        ea.experiment_group,
        COUNT(o.order_id) AS night_orders
    FROM experiment_assignment ea
    LEFT JOIN orders_delivered o
        ON ea.customer_id = o.customer_id
       AND o.created_at_ist >= '2026-09-28 00:00:00'
       AND CAST(strftime('%H', o.created_at_ist) AS INTEGER) BETWEEN 0 AND 3
    GROUP BY ea.customer_id, ea.experiment_group
),
group_stats AS (
    SELECT
        experiment_group,
        COUNT(*) AS assigned_users,
        SUM(night_orders) AS total_night_orders,
        AVG(night_orders * 1.0) AS orders_per_assigned_user,
        SUM(CASE WHEN night_orders > 0 THEN 1 ELSE 0 END) AS converters,
        ROUND(100.0 * SUM(CASE WHEN night_orders > 0 THEN 1 ELSE 0 END) / COUNT(*), 4) AS conversion_pct
    FROM user_night_orders
    GROUP BY experiment_group
)
SELECT
    g.experiment_group,
    g.assigned_users,
    g.total_night_orders,
    g.converters,
    g.conversion_pct,
    ROUND(g.orders_per_assigned_user, 4) AS orders_per_assigned_user,
    ROUND(
        100.0 * (
            (SELECT orders_per_assigned_user FROM group_stats WHERE experiment_group = 'free_delivery')
            / (SELECT orders_per_assigned_user FROM group_stats WHERE experiment_group = 'control')
            - 1.0
        ),
        2
    ) AS lift_pct_free_vs_control
FROM group_stats g
ORDER BY g.experiment_group DESC;
