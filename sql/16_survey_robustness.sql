-- Does the survey-timing gap in 10_survey_timing.sql survive stricter comparisons?
-- Every row compares orders late by the same number of days. Later rows also hold a second thing fixed, so the gap
-- cannot come from, for example, remote states or one bad month. Strata need min_stratum_reviews reviews on each side.
-- The last row repeats the first for single-seller orders with standard errors clustered by seller, because orders
-- from one seller are not independent.
WITH late AS (
    SELECT order_id, seller_id, n_sellers, days_late, customer_state, purchase_month, promised_days, review_score,
           surveyed_before_delivery AS early
    FROM delivered
    WHERE is_late AND review_score IS NOT NULL
),
specs AS (
    SELECT '1: days late' AS matched_on, days_late, '' AS extra, review_score, early FROM late
    UNION ALL
    SELECT '2: days late and customer state', days_late, customer_state, review_score, early FROM late
    UNION ALL
    SELECT '3: days late and purchase month', days_late, CAST(purchase_month AS VARCHAR), review_score, early FROM late
    UNION ALL
    SELECT '4: days late and weeks promised', days_late, CAST(promised_days // 7 AS VARCHAR), review_score, early FROM late
    UNION ALL
    SELECT '5: days late, orders with one review only', days_late, '', review_score, early
    FROM late
    SEMI JOIN (SELECT order_id FROM reviews GROUP BY 1 HAVING count(*) = 1) USING (order_id)
),
strata AS (
    SELECT matched_on, days_late, extra,
           count(*) FILTER (WHERE early)                                                        AS n_before,
           count(*) FILTER (WHERE NOT early)                                                    AS n_after,
           avg(review_score) FILTER (WHERE early) - avg(review_score) FILTER (WHERE NOT early)  AS gap,
           var_samp(review_score) FILTER (WHERE early) / count(*) FILTER (WHERE early)
             + var_samp(review_score) FILTER (WHERE NOT early) / count(*) FILTER (WHERE NOT early) AS gap_var
    FROM specs
    GROUP BY ALL
    HAVING n_before >= getvariable('min_stratum_reviews') AND n_after >= getvariable('min_stratum_reviews')
),
pooled AS (
    SELECT matched_on, count(*) AS strata, sum(n_before) AS n_before, sum(n_after) AS n_after,
           sum(least(n_before, n_after) * gap) / sum(least(n_before, n_after))                        AS gap,
           sqrt(sum(least(n_before, n_after) ** 2 * gap_var)) / sum(least(n_before, n_after))         AS se
    FROM strata
    GROUP BY 1
),
single AS (
    SELECT seller_id, days_late, early, review_score,
           count(*) FILTER (WHERE early) OVER d            AS n_before,
           count(*) FILTER (WHERE NOT early) OVER d        AS n_after,
           avg(review_score) OVER (PARTITION BY days_late, early) AS group_mean
    FROM late
    WHERE n_sellers = 1
    WINDOW d AS (PARTITION BY days_late)
    QUALIFY n_before >= getvariable('min_stratum_reviews') AND n_after >= getvariable('min_stratum_reviews')
),
single_days AS (
    SELECT days_late, any_value(n_before) AS n_before, any_value(n_after) AS n_after,
           least(any_value(n_before), any_value(n_after)) AS w,
           any_value(group_mean) FILTER (WHERE early) - any_value(group_mean) FILTER (WHERE NOT early) AS gap
    FROM single
    GROUP BY 1
),
-- Each seller's total pull on the weighted gap; the sum of squares is the cluster-robust variance.
seller_pull AS (
    SELECT seller_id,
           sum(least(n_before, n_after) / (SELECT sum(w) FROM single_days)
               * CASE WHEN early THEN (review_score - group_mean) / n_before
                      ELSE -(review_score - group_mean) / n_after END) AS pull
    FROM single
    GROUP BY 1
),
clustered AS (
    SELECT '6: days late, errors clustered by seller' AS matched_on, count(*) AS strata,
           sum(n_before) AS n_before, sum(n_after) AS n_after, sum(w * gap) / sum(w) AS gap,
           (SELECT sqrt(sum(pull ** 2)) FROM seller_pull) AS se
    FROM single_days
    HAVING count(*) > 0
)
SELECT matched_on, strata,
       CAST(n_before AS BIGINT)       AS surveyed_before,
       CAST(n_after AS BIGINT)        AS surveyed_after,
       round(gap, 2)                  AS gap,
       round(gap - 1.96 * se, 2)      AS gap_ci_low,
       round(gap + 1.96 * se, 2)      AS gap_ci_high
FROM (SELECT * FROM pooled UNION ALL SELECT * FROM clustered)
ORDER BY matched_on;
