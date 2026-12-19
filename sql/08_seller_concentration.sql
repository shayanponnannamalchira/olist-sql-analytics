-- How concentrated is revenue among sellers? Share of item value from the top x% of sellers.
WITH per_seller AS (
    SELECT i.seller_id, sum(i.price) AS revenue
    FROM order_items i
    JOIN orders o USING (order_id)
    WHERE o.order_status NOT IN ('canceled', 'unavailable')
    GROUP BY 1
),
ranked AS (
    SELECT revenue,
           row_number() OVER (ORDER BY revenue DESC) AS rnk,
           count(*) OVER ()                          AS n,
           sum(revenue) OVER ()                      AS total
    FROM per_seller
)
SELECT top_pct,
       any_value(n)                                                         AS sellers,
       round(100 * sum(revenue) FILTER (WHERE rnk <= ceil(n * top_pct / 100.0)) / any_value(total), 1) AS revenue_share_pct
FROM ranked, (VALUES (1), (5), (10), (20), (50)) t(top_pct)
GROUP BY top_pct
ORDER BY top_pct;
