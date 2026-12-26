-- Step 4: Weekly novelty check & new vs repeat night customers by experiment group
WITH first_night AS (
    SELECT
        customer_id,
        MIN(launch_week_num) AS first_night_week
    FROM orders_delivered
    WHERE since_launch = 1 AND is_night = 1
    GROUP BY customer_id
)
SELECT
    o.launch_week_num AS week_num,
    o.experiment_group,
    COUNT(*) AS night_orders,
    COUNT(DISTINCT o.customer_id) AS active_night_users,
    COUNT(DISTINCT CASE WHEN fn.first_night_week = o.launch_week_num THEN o.customer_id END) AS new_night_users,
    COUNT(DISTINCT CASE WHEN fn.first_night_week < o.launch_week_num THEN o.customer_id END) AS repeat_night_users,
    ROUND(AVG(o.gmv), 2) AS avg_gmv,
    ROUND(AVG(o.delivery_fee), 2) AS avg_fee
FROM orders_delivered o
JOIN first_night fn ON o.customer_id = fn.customer_id
WHERE o.since_launch = 1 AND o.is_night = 1
GROUP BY o.launch_week_num, o.experiment_group
ORDER BY o.launch_week_num, o.experiment_group DESC;
