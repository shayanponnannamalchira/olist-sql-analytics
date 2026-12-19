-- Gross merchandise value (items + freight) and orders by purchase month, with month-on-month growth.
-- Cancelled and unavailable orders are excluded. Months with few orders (edges of the data, see run.py) are dropped.
WITH monthly AS (
    SELECT purchase_month,
           count(*)  AS orders,
           sum(gmv)  AS gmv
    FROM order_facts
    WHERE order_status NOT IN ('canceled', 'unavailable') AND gmv IS NOT NULL
    GROUP BY 1
    HAVING count(*) >= getvariable('min_month_orders')
)
SELECT strftime(purchase_month, '%Y-%m')                                AS month,
       orders,
       round(gmv, 0)                                                    AS gmv_brl,
       round(gmv / orders, 2)                                           AS avg_order_value,
       -- growth only against the calendar month before; a gap in the data gives NULL, not a fake jump
       CASE WHEN lag(purchase_month) OVER w = purchase_month - INTERVAL 1 MONTH
            THEN round(100 * (gmv / lag(gmv) OVER w - 1), 1) END        AS gmv_growth_pct
FROM monthly
WINDOW w AS (ORDER BY purchase_month)
ORDER BY purchase_month;
