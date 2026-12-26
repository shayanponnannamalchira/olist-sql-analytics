-- Does a late first order stop customers from coming back? Share who order again within 180 days AFTER the first
-- delivery. Only first orders whose full 180-day window ends inside the data count, so both groups have equal time.
WITH data_end AS (
    SELECT max(purchase_month) + INTERVAL 1 MONTH AS ends_at
    FROM (SELECT purchase_month FROM order_facts GROUP BY 1 HAVING count(*) >= getvariable('min_month_orders'))
),
first_orders AS (
    SELECT customer_unique_id, order_id, delivered_at, is_late
    FROM delivered
    QUALIFY row_number() OVER (PARTITION BY customer_unique_id ORDER BY purchased_at, order_id) = 1
),
outcome AS (
    SELECT f.is_late,
           EXISTS (SELECT 1 FROM order_facts o
                   WHERE o.customer_unique_id = f.customer_unique_id
                     AND o.order_status NOT IN ('canceled', 'unavailable')
                     AND o.purchased_at > f.delivered_at
                     AND o.purchased_at <= f.delivered_at + INTERVAL 180 DAY) AS came_back
    FROM first_orders f
    WHERE f.delivered_at + INTERVAL 180 DAY <= (SELECT ends_at FROM data_end)
),
rates AS (
    SELECT count(*) FILTER (WHERE is_late)                         AS n_late,
           count(*) FILTER (WHERE NOT is_late)                     AS n_ontime,
           avg(CAST(came_back AS INT)) FILTER (WHERE is_late)      AS p_late,
           avg(CAST(came_back AS INT)) FILTER (WHERE NOT is_late)  AS p_ontime
    FROM outcome
),
diff AS (
    SELECT *, sqrt(p_late * (1 - p_late) / n_late + p_ontime * (1 - p_ontime) / n_ontime) AS se FROM rates
)
SELECT n_late                                            AS late_first_orders,
       n_ontime                                          AS ontime_first_orders,
       round(100 * p_late, 2)                            AS repeat_after_late_pct,
       round(100 * p_ontime, 2)                          AS repeat_after_ontime_pct,
       round(100 * (p_late - p_ontime), 2)               AS diff_pp,
       round(100 * (p_late - p_ontime - 1.96 * se), 2)   AS diff_ci_low,
       round(100 * (p_late - p_ontime + 1.96 * se), 2)   AS diff_ci_high
FROM diff;
