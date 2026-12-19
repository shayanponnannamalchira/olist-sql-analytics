-- Late-delivery rate and delivery time by customer state (states with enough delivered orders, see run.py).
SELECT customer_state                                  AS state,
       count(*)                                        AS delivered_orders,
       round(100 * avg(CAST(is_late AS INT)), 1)       AS late_pct,
       round(median(days_to_deliver), 1)               AS median_days_to_deliver,
       round(avg(review_score), 2)                     AS avg_review
FROM delivered
GROUP BY 1
HAVING count(*) >= getvariable('min_state_orders')
ORDER BY late_pct DESC;
