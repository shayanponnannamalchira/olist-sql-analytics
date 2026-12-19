-- Top 15 categories by revenue, with late rate and review score. An order counts in every category it contains.
WITH cat_orders AS (
    SELECT DISTINCT i.order_id, p.category
    FROM order_items i JOIN products p USING (product_id)
),
cat_revenue AS (
    SELECT p.category, sum(i.price) AS revenue
    FROM order_items i
    JOIN products p USING (product_id)
    JOIN orders o USING (order_id)
    WHERE o.order_status NOT IN ('canceled', 'unavailable')
    GROUP BY 1
)
SELECT r.category,
       round(r.revenue, 0)                              AS revenue_brl,
       count(d.order_id)                                AS delivered_orders,
       round(100 * avg(CAST(d.is_late AS INT)), 1)      AS late_pct,
       round(avg(d.review_score), 2)                    AS avg_review
FROM cat_revenue r
JOIN cat_orders c USING (category)
JOIN delivered d USING (order_id)
GROUP BY r.category, r.revenue
ORDER BY r.revenue DESC
LIMIT 15;
