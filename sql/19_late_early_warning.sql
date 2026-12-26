-- Can a late order be spotted on the day the seller hands it to the carrier?
-- Score = share of recent parcels on the same route (seller state to customer state) whose transit took longer than the
-- days this order has left. "Recent" means delivered in the 90 days before the handover month began, so the score uses
-- nothing that happened later. Orders are ranked by score and cut into ten equal groups; group 1 is the riskiest.
WITH shipped AS (
    SELECT d.order_id, d.is_late, d.delivered_at,
           s.seller_state || '-' || d.customer_state                                       AS route,
           date_trunc('month', d.shipped_at)                                               AS ship_month,
           date_diff('day', CAST(d.shipped_at AS DATE), CAST(d.delivered_at AS DATE))      AS transit_days,
           date_diff('day', CAST(d.shipped_at AS DATE), CAST(d.estimated_at AS DATE))      AS days_left
    FROM delivered d
    JOIN sellers s USING (seller_id)
    WHERE d.n_sellers = 1 AND d.shipped_at BETWEEN d.purchased_at AND d.delivered_at
),
history AS (
    SELECT m.ship_month, h.route, h.transit_days, count(*) AS parcels
    FROM (SELECT DISTINCT ship_month FROM shipped) m
    JOIN shipped h ON h.delivered_at < m.ship_month AND h.delivered_at >= m.ship_month - INTERVAL 90 DAY
    GROUP BY ALL
),
scored AS (
    SELECT s.order_id, s.is_late,
           coalesce(sum(h.parcels) FILTER (WHERE h.transit_days > s.days_left), 0) / sum(h.parcels) AS score
    FROM shipped s
    JOIN history h USING (ship_month, route)
    GROUP BY s.order_id, s.is_late
    HAVING sum(h.parcels) >= getvariable('min_route_history')
),
ranked AS (
    SELECT *, ntile(10) OVER (ORDER BY score DESC, order_id) AS risk_group
    FROM scored
)
SELECT risk_group,
       count(*)                                                                      AS orders,
       round(min(score), 3)                                                          AS lowest_score,
       round(100 * avg(CAST(is_late AS INT)), 1)                                     AS late_pct,
       round(100.0 * count(*) FILTER (WHERE is_late)
             / sum(count(*) FILTER (WHERE is_late)) OVER (), 1)                      AS share_of_late_pct,
       round(100.0 * sum(count(*) FILTER (WHERE is_late)) OVER (ORDER BY risk_group)
             / sum(count(*) FILTER (WHERE is_late)) OVER (), 1)                      AS cumulative_share_of_late_pct
FROM ranked
GROUP BY risk_group
ORDER BY risk_group;
