-- Is the drop in reviews tied to lateness itself, or do bad sellers both ship late and get bad reviews?
-- Compare late and on-time orders FROM THE SAME SELLER, then average the gaps, weighting each seller by
-- the smaller of its two group sizes. The 95% interval treats sellers as strata. Single-seller orders only, sellers with enough late and on-time orders (see run.py).
WITH per_seller AS (
    SELECT seller_id,
           avg(review_score) FILTER (WHERE is_late)      AS late_avg,
           avg(review_score) FILTER (WHERE NOT is_late)  AS ontime_avg,
           var_samp(review_score) FILTER (WHERE is_late)      AS late_var,
           var_samp(review_score) FILTER (WHERE NOT is_late)  AS ontime_var,
           count(*) FILTER (WHERE is_late)               AS n_late,
           count(*) FILTER (WHERE NOT is_late)           AS n_ontime
    FROM delivered
    WHERE n_sellers = 1 AND review_score IS NOT NULL
    GROUP BY seller_id
    HAVING count(*) FILTER (WHERE is_late) >= getvariable('min_seller_orders')
       AND count(*) FILTER (WHERE NOT is_late) >= getvariable('min_seller_orders')
),
weighted AS (
    SELECT *, late_avg - ontime_avg AS gap, least(n_late, n_ontime) AS w FROM per_seller
),
within AS (
    SELECT sum(w * gap) / sum(w)                                                          AS gap,
           sqrt(sum(w * w * (late_var / n_late + ontime_var / n_ontime))) / sum(w)       AS se,
           count(*)                                                                      AS sellers
    FROM weighted
),
pooled AS (
    SELECT avg(review_score) FILTER (WHERE is_late) - avg(review_score) FILTER (WHERE NOT is_late) AS gap,
           sqrt(var_samp(review_score) FILTER (WHERE is_late) / count(*) FILTER (WHERE is_late)
              + var_samp(review_score) FILTER (WHERE NOT is_late) / count(*) FILTER (WHERE NOT is_late)) AS se
    FROM delivered
    WHERE n_sellers = 1 AND review_score IS NOT NULL
)
SELECT 'pooled (all single-seller orders)'   AS comparison,
       round(gap, 2)                          AS late_minus_ontime_review,
       round(gap - 1.96 * se, 2)              AS ci_low,
       round(gap + 1.96 * se, 2)              AS ci_high,
       NULL::BIGINT                           AS sellers
FROM pooled
UNION ALL
SELECT 'within seller',
       round(gap, 2),
       round(gap - 1.96 * se, 2),
       round(gap + 1.96 * se, 2),
       sellers
FROM within;
