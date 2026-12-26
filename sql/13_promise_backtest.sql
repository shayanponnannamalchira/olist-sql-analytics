-- Could Olist promise faster delivery? Backtest of a simple rule: promise the p-th percentile of recent delivery times
-- on the same route (seller state to customer state). For each month the rule sees only orders DELIVERED in the 90 days
-- before the month began, so nothing from the future leaks in. All rows cover the same orders.
WITH base AS (
    SELECT s.seller_state || '-' || d.customer_state                                     AS route,
           d.purchase_month,
           d.delivered_at,
           date_diff('day', CAST(d.purchased_at AS DATE), CAST(d.delivered_at AS DATE))   AS actual_days,
           d.promised_days
    FROM delivered d
    JOIN sellers s USING (seller_id)
    WHERE d.n_sellers = 1
),
months AS (SELECT DISTINCT purchase_month AS test_month FROM base),
history AS (
    SELECT m.test_month, b.route,
           quantile_cont(b.actual_days, [0.90, 0.93, 0.95, 0.97]) AS q
    FROM months m
    JOIN base b ON b.delivered_at < m.test_month AND b.delivered_at >= m.test_month - INTERVAL 90 DAY
    GROUP BY 1, 2
    HAVING count(*) >= getvariable('min_route_history')
),
scored AS (
    SELECT b.actual_days, b.promised_days, h.q
    FROM base b
    JOIN history h ON h.route = b.route AND h.test_month = b.purchase_month
),
rules AS (
    SELECT '0: actual Olist promise' AS rule, actual_days, promised_days AS promise FROM scored
    UNION ALL
    SELECT p.name, s.actual_days, ceil(s.q[p.i])
    FROM scored s,
         (VALUES (1, '1: route P90'), (2, '2: route P93'), (3, '3: route P95'), (4, '4: route P97')) p(i, name)
)
SELECT rule,
       count(*)                                                    AS orders,
       round(avg(promise), 1)                                      AS avg_promised_days,
       round(100 * avg(CAST(actual_days > promise AS INT)), 1)     AS late_pct
FROM rules
GROUP BY rule
ORDER BY rule;
