-- Was the customer asked for a review before the late parcel arrived?
-- Surveys go out shortly after the promised date even when the order is still in transit, so many "late" reviews
-- rate a parcel the customer does not have yet. The last row compares surveys sent before and after delivery among
-- orders that were late by the SAME number of days, weighting each day by the smaller of its two groups.
-- Averages over fewer than min_matched_reviews reviews (see run.py) are left empty.
WITH late AS (
    SELECT days_late, review_score, surveyed_before_delivery AS early
    FROM delivered
    WHERE is_late AND review_score IS NOT NULL
),
by_bucket AS (
    SELECT CASE WHEN days_late <= 3 THEN '1: 1-3 days late'
                WHEN days_late <= 7 THEN '2: 4-7 days late'
                ELSE                     '3: 8+ days late' END  AS lateness,
           count(*) FILTER (WHERE early)                        AS surveyed_before,
           count(*) FILTER (WHERE NOT early)                    AS surveyed_after,
           CASE WHEN surveyed_before >= getvariable('min_matched_reviews')
                THEN avg(review_score) FILTER (WHERE early) END      AS score_before,
           CASE WHEN surveyed_after >= getvariable('min_matched_reviews')
                THEN avg(review_score) FILTER (WHERE NOT early) END  AS score_after,
           NULL::DOUBLE                                         AS gap,
           NULL::DOUBLE                                         AS se
    FROM late
    GROUP BY 1
),
by_day AS (
    SELECT days_late,
           count(*) FILTER (WHERE early)                  AS n_before,
           count(*) FILTER (WHERE NOT early)              AS n_after,
           avg(review_score) FILTER (WHERE early)         AS score_before,
           avg(review_score) FILTER (WHERE NOT early)     AS score_after,
           var_samp(review_score) FILTER (WHERE early)     AS var_before,
           var_samp(review_score) FILTER (WHERE NOT early) AS var_after
    FROM late
    GROUP BY 1
    HAVING n_before >= getvariable('min_matched_reviews') AND n_after >= getvariable('min_matched_reviews')
),
weighted AS (SELECT *, least(n_before, n_after) AS w FROM by_day),
matched AS (
    SELECT '4: matched on exact days late'                    AS lateness,
           sum(n_before)                                      AS surveyed_before,
           sum(n_after)                                       AS surveyed_after,
           sum(w * score_before) / sum(w)                     AS score_before,
           sum(w * score_after) / sum(w)                      AS score_after,
           sum(w * (score_before - score_after)) / sum(w)     AS gap,
           sqrt(sum(w * w * (var_before / n_before + var_after / n_after))) / sum(w) AS se
    FROM weighted
    HAVING count(*) > 0
)
SELECT lateness,
       CAST(surveyed_before AS BIGINT)                                                 AS surveyed_before,
       CAST(surveyed_after AS BIGINT)                                                  AS surveyed_after,
       round(100.0 * surveyed_before / (surveyed_before + surveyed_after), 1)          AS pct_surveyed_before,
       round(score_before, 2)                                                          AS score_before,
       round(score_after, 2)                                                           AS score_after,
       round(coalesce(gap, score_before - score_after), 2)                             AS gap,
       round(gap - 1.96 * se, 2)                                                       AS gap_ci_low,
       round(gap + 1.96 * se, 2)                                                       AS gap_ci_high
FROM (SELECT * FROM by_bucket UNION ALL SELECT * FROM matched)
ORDER BY lateness;
