-- Where do 1 and 2 star reviews of delivered orders come from? Splits orders by lateness and survey timing.
SELECT CASE WHEN NOT is_late                  THEN '1: on time or early'
            WHEN NOT surveyed_before_delivery THEN '2: late, surveyed after arrival'
            ELSE                                   '3: late, surveyed before arrival' END         AS order_group,
       count(*)                                                                                   AS orders,
       round(100.0 * count(*) / sum(count(*)) OVER (), 1)                                         AS share_of_orders_pct,
       count(*) FILTER (WHERE review_score <= 2)                                                  AS low_reviews,
       round(100.0 * count(*) FILTER (WHERE review_score <= 2)
             / sum(count(*) FILTER (WHERE review_score <= 2)) OVER (), 1)                         AS share_of_low_reviews_pct,
       round(100.0 * count(*) FILTER (WHERE review_score <= 2) / count(*), 1)                     AS low_review_pct
FROM delivered
WHERE review_score IS NOT NULL
GROUP BY 1
ORDER BY 1;
