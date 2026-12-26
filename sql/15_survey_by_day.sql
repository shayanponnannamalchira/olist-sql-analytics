-- Late orders by exact days late, split by whether the review survey was sent before or after the parcel arrived.
-- Orders 15 or more days late are grouped in the last row.
SELECT least(days_late, 15)                                       AS days_late,
       count(*)                                                   AS late_orders,
       count(*) FILTER (WHERE surveyed_before_delivery)           AS surveyed_before,
       count(*) FILTER (WHERE NOT surveyed_before_delivery)       AS surveyed_after,
       round(avg(review_score), 2)                                AS avg_review
FROM delivered
WHERE is_late AND review_score IS NOT NULL
GROUP BY 1
ORDER BY 1;
