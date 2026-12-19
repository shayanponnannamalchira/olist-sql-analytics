-- Monthly cohorts by first purchase. Share of each cohort that bought again 1-6 months later.
-- customer_unique_id identifies a person; customer_id is new for every order.
WITH firsts AS (
    SELECT customer_unique_id, min(purchase_month) AS cohort
    FROM order_facts
    WHERE order_status NOT IN ('canceled', 'unavailable')
    GROUP BY 1
),
activity AS (
    SELECT DISTINCT f.customer_unique_id, f.cohort,
           date_diff('month', f.cohort, o.purchase_month) AS months_after
    FROM firsts f
    JOIN order_facts o USING (customer_unique_id)
    WHERE o.order_status NOT IN ('canceled', 'unavailable')
),
sizes AS (SELECT cohort, count(*) AS customers FROM firsts GROUP BY 1),
-- The last month with real volume; the final weeks of the export hold only a handful of orders.
data_end AS (
    SELECT max(purchase_month) AS last_month
    FROM (SELECT purchase_month FROM order_facts GROUP BY 1 HAVING count(*) >= getvariable('min_month_orders'))
)
SELECT strftime(a.cohort, '%Y-%m')                                                     AS cohort,
       s.customers,
       round(100.0 * count(*) FILTER (WHERE months_after = 1) / s.customers, 2)       AS m1_pct,
       round(100.0 * count(*) FILTER (WHERE months_after = 3) / s.customers, 2)       AS m3_pct,
       round(100.0 * count(*) FILTER (WHERE months_after = 6) / s.customers, 2)       AS m6_pct,
       round(100.0 * count(DISTINCT customer_unique_id) FILTER (WHERE months_after BETWEEN 1 AND 6) / s.customers, 2)
                                                                                       AS any_1_to_6_pct
FROM activity a
JOIN sizes s USING (cohort)
WHERE s.customers >= getvariable('min_cohort_customers')
  AND a.cohort <= (SELECT last_month FROM data_end) - INTERVAL 6 MONTH   -- full 6-month window only
GROUP BY a.cohort, s.customers
ORDER BY a.cohort;
