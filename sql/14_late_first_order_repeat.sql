-- Does a late first order stop customers from coming back? Share who order again within 180 days AFTER the first
-- delivery. Only first orders whose full 180-day window ends inside the data count, so both groups have equal time.
-- Late orders cluster in some states and months, so the second row compares customers within the same state and
-- purchase month, weighting each pair of groups by its number of late first orders.
WITH data_end AS (
    SELECT max(purchase_month) + INTERVAL 1 MONTH AS ends_at
    FROM (SELECT purchase_month FROM order_facts GROUP BY 1 HAVING count(*) >= getvariable('min_month_orders'))
),
first_orders AS (
    SELECT customer_unique_id, delivered_at, is_late, customer_state, purchase_month
    FROM delivered
    QUALIFY row_number() OVER (PARTITION BY customer_unique_id ORDER BY purchased_at, order_id) = 1
),
outcome AS (
    SELECT f.is_late, f.customer_state, f.purchase_month,
           EXISTS (SELECT 1 FROM order_facts o
                   WHERE o.customer_unique_id = f.customer_unique_id
                     AND o.order_status NOT IN ('canceled', 'unavailable')
                     AND o.purchased_at > f.delivered_at
                     AND o.purchased_at <= f.delivered_at + INTERVAL 180 DAY)::INT AS came_back
    FROM first_orders f
    WHERE f.delivered_at + INTERVAL 180 DAY <= (SELECT ends_at FROM data_end)
),
grouped AS (
    SELECT '1: all customers' AS comparison, '' AS state, NULL::TIMESTAMP AS month, is_late, came_back FROM outcome
    UNION ALL
    SELECT '2: same state and purchase month', customer_state, purchase_month, is_late, came_back FROM outcome
),
strata AS (
    SELECT comparison,
           count(*) FILTER (WHERE is_late)               AS n_late,
           count(*) FILTER (WHERE NOT is_late)           AS n_ontime,
           avg(came_back) FILTER (WHERE is_late)         AS p_late,
           avg(came_back) FILTER (WHERE NOT is_late)     AS p_ontime,
           var_samp(came_back) FILTER (WHERE is_late)     AS var_late,
           var_samp(came_back) FILTER (WHERE NOT is_late) AS var_ontime
    FROM grouped
    GROUP BY comparison, state, month
    HAVING n_late >= 2 AND n_ontime >= 2
),
pooled AS (
    SELECT comparison,
           sum(n_late)                                                                          AS late_first_orders,
           sum(n_ontime)                                                                        AS ontime_first_orders,
           sum(n_late * p_late) / sum(n_late)                                                   AS p_late,
           sum(n_late * p_ontime) / sum(n_late)                                                 AS p_ontime,
           sqrt(sum(n_late ** 2 * (var_late / n_late + var_ontime / n_ontime))) / sum(n_late)    AS se
    FROM strata
    GROUP BY comparison
)
SELECT comparison,
       CAST(late_first_orders AS BIGINT)                 AS late_first_orders,
       CAST(ontime_first_orders AS BIGINT)               AS ontime_first_orders,
       round(100 * p_late, 2)                            AS repeat_after_late_pct,
       round(100 * p_ontime, 2)                          AS repeat_after_ontime_pct,
       round(100 * (p_late - p_ontime), 2)               AS diff_pp,
       round(100 * (p_late - p_ontime - 1.96 * se), 2)   AS diff_ci_low,
       round(100 * (p_late - p_ontime + 1.96 * se), 2)   AS diff_ci_high
FROM pooled
ORDER BY comparison;
