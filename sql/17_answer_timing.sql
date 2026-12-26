-- Among orders 1-7 days late: does the score follow when the survey was SENT or when it was ANSWERED?
-- Customers choose when to answer, so this describes the mechanism; 10 and 16 carry the comparison.
SELECT CASE WHEN surveyed_before_delivery THEN 'sent before arrival' ELSE 'sent after arrival' END   AS survey,
       CASE WHEN answered_at < delivered_at THEN 'answered before arrival'
            ELSE 'answered after arrival' END                                                        AS answer,
       count(*)                                                                                      AS late_orders,
       round(avg(review_score), 2)                                                                   AS avg_review
FROM delivered
WHERE days_late BETWEEN 1 AND 7 AND review_score IS NOT NULL
GROUP BY 1, 2
ORDER BY 1 DESC, 2 DESC;
