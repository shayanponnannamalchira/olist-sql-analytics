-- Is the drop in reviews caused by lateness, or do bad sellers both ship late and get bad reviews?
-- Compare late and on-time orders FROM THE SAME SELLER, then average the gaps, weighting each seller by
-- the smaller of its two group sizes. Single-seller orders only, sellers with enough late and on-time orders (see run.py).
WITH per_seller AS (
    SELECT seller_id,
           avg(review_score) FILTER (WHERE is_late)      AS late_avg,
           avg(review_score) FILTER (WHERE NOT is_late)  AS ontime_avg,
           count(*) FILTER (WHERE is_late)               AS n_late,
           count(*) FILTER (WHERE NOT is_late)           AS n_ontime
    FROM delivered
    WHERE n_sellers = 1 AND review_score IS NOT NULL
    GROUP BY seller_id
    HAVING count(*) FILTER (WHERE is_late) >= getvariable('min_seller_orders')
       AND count(*) FILTER (WHERE NOT is_late) >= getvariable('min_seller_orders')
),
pooled AS (
    SELECT avg(review_score) FILTER (WHERE is_late) - avg(review_score) FILTER (WHERE NOT is_late) AS gap
    FROM delivered
    WHERE n_sellers = 1 AND review_score IS NOT NULL
)
SELECT 'pooled (all single-seller orders)'   AS comparison,
       round((SELECT gap FROM pooled), 2)     AS late_minus_ontime_review,
       NULL::BIGINT                           AS sellers
UNION ALL
SELECT 'within seller',
       round(sum((late_avg - ontime_avg) * least(n_late, n_ontime)) / sum(least(n_late, n_ontime)), 2),
       count(*)
FROM per_seller;
