-- Every item has a deadline for the seller to hand it to the carrier. How much lateness starts with a missed deadline?
SELECT CASE WHEN shipped_at > ship_deadline THEN 'missed deadline' ELSE 'met deadline' END  AS seller_handover,
       count(*)                                                                    AS orders,
       round(100.0 * count(*) / sum(count(*)) OVER (), 1)                          AS share_of_orders_pct,
       round(100 * avg(CAST(is_late AS INT)), 1)                                   AS late_pct,
       round(100.0 * count(*) FILTER (WHERE is_late)
             / sum(count(*) FILTER (WHERE is_late)) OVER (), 1)                    AS share_of_late_pct,
       round(avg(review_score), 2)                                                 AS avg_review
FROM delivered
WHERE shipped_at >= purchased_at AND ship_deadline IS NOT NULL
GROUP BY 1
ORDER BY 1;
