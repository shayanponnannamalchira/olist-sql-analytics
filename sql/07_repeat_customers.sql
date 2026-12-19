-- How many customers ever came back, and what share of revenue repeat customers bring.
WITH per_customer AS (
    SELECT customer_unique_id, count(*) AS orders, sum(gmv) AS gmv
    FROM order_facts
    WHERE order_status NOT IN ('canceled', 'unavailable') AND gmv IS NOT NULL
    GROUP BY 1
)
SELECT count(*)                                                                  AS customers,
       round(100.0 * count(*) FILTER (WHERE orders >= 2) / count(*), 2)          AS repeat_customer_pct,
       round(100.0 * sum(gmv) FILTER (WHERE orders >= 2) / sum(gmv), 2)          AS repeat_revenue_pct,
       round(avg(orders), 3)                                                     AS avg_orders_per_customer
FROM per_customer;
