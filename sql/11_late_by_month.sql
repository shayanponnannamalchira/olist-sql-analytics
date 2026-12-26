-- When were orders late, and which stage slowed down: the seller's handling or the carrier's transit?
-- Orders with a carrier date before the purchase date are data-entry errors and are left out.
SELECT strftime(purchase_month, '%Y-%m')                                               AS month,
       count(*)                                                                        AS delivered_orders,
       round(100 * avg(CAST(is_late AS INT)), 1)                                       AS late_pct,
       round(100.0 * count(*) FILTER (WHERE is_late)
             / sum(count(*) FILTER (WHERE is_late)) OVER (), 1)                        AS share_of_all_late_pct,
       median(promised_days)                                                           AS median_promised_days,
       median(date_diff('day', purchased_at, shipped_at))                              AS median_handling_days,
       median(date_diff('day', shipped_at, delivered_at))                              AS median_transit_days,
       round(quantile_cont(date_diff('day', shipped_at, delivered_at), 0.9), 0)        AS p90_transit_days
FROM delivered
WHERE shipped_at >= purchased_at
GROUP BY purchase_month
HAVING count(*) >= getvariable('min_month_orders')
ORDER BY purchase_month;
