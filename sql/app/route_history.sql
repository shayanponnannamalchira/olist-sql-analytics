-- Transit times on one route (seller state to customer state) that were known when the handover month began:
-- parcels delivered in the 90 days before it. Same rules as 19_late_early_warning.sql.
-- Parameters: seller state, customer state, first day of the handover month.
SELECT date_diff('day', CAST(d.shipped_at AS DATE), CAST(d.delivered_at AS DATE)) AS transit_days,
       count(*)                                                                   AS parcels
FROM delivered d
JOIN sellers s USING (seller_id)
WHERE d.n_sellers = 1 AND d.shipped_at BETWEEN d.purchased_at AND d.delivered_at
  AND s.seller_state = $seller_state AND d.customer_state = $customer_state
  AND d.delivered_at < CAST($month AS TIMESTAMP)
  AND d.delivered_at >= CAST($month AS TIMESTAMP) - INTERVAL 90 DAY
GROUP BY transit_days
ORDER BY transit_days;
