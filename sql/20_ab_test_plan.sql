-- How long would an A/B test of "hold the survey until delivery" take?
-- Eligible orders are those whose survey would go out before the parcel arrives. Two equal groups, 5% two-sided
-- significance, 80% power: n per group = 2 * (1.96 + 0.84)^2 * variance / effect^2. The variance is that of all late
-- orders, which is larger than for early-surveyed ones alone, so the plan errs towards a longer test.
WITH monthly AS (
    SELECT purchase_month, count(*) FILTER (WHERE is_late AND surveyed_before_delivery) AS eligible
    FROM delivered
    GROUP BY 1
    HAVING count(*) >= getvariable('min_month_orders')
    ORDER BY purchase_month DESC
    LIMIT 12
),
volume AS (SELECT avg(eligible) AS eligible_per_month FROM monthly),
spread AS (SELECT var_samp(review_score) AS variance FROM delivered WHERE is_late AND review_score IS NOT NULL),
plan AS (
    SELECT effect, eligible_per_month, sqrt(variance) AS sd,
           ceil(2 * (1.96 + 0.84) ** 2 * variance / effect ** 2) AS n_per_group
    FROM volume, spread, (VALUES (0.2), (0.3), (0.5), (1.0)) t(effect)
)
SELECT CAST(effect AS DOUBLE)                              AS smallest_effect_stars,
       round(sd, 2)                                        AS score_sd,
       CAST(n_per_group AS BIGINT)                         AS orders_per_group,
       round(eligible_per_month, 0)                        AS eligible_orders_per_month,
       round(2 * n_per_group / eligible_per_month, 1)      AS months_needed
FROM plan
ORDER BY effect;
