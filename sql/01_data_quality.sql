-- Each row is one check. `failures` should be 0 unless the note explains why it is accepted.
SELECT 'orders: duplicate order_id' AS check_name,
       (SELECT count(*) - count(DISTINCT order_id) FROM orders) AS failures,
       'primary key' AS note
UNION ALL
SELECT 'order_items: item without an order',
       (SELECT count(*) FROM order_items i ANTI JOIN orders o USING (order_id)),
       'foreign key'
UNION ALL
SELECT 'orders: order without a customer',
       (SELECT count(*) FROM orders o ANTI JOIN customers c USING (customer_id)),
       'foreign key'
UNION ALL
SELECT 'orders: no items',
       (SELECT count(*) FROM orders o ANTI JOIN order_items i USING (order_id)),
       'accepted: mostly cancelled or unavailable orders; excluded from revenue'
UNION ALL
SELECT 'delivered status but no delivery date',
       (SELECT count(*) FROM orders WHERE order_status = 'delivered' AND delivered_at IS NULL),
       'accepted: dropped from delivery analysis'
UNION ALL
SELECT 'delivered before purchase',
       (SELECT count(*) FROM orders WHERE delivered_at < purchased_at),
       'impossible timestamps'
UNION ALL
SELECT 'handed to carrier before purchase',
       (SELECT count(*) FROM orders WHERE shipped_at < purchased_at),
       'accepted: data-entry errors; excluded where the carrier date is used'
UNION ALL
SELECT 'payments differ from items + freight by more than 1 BRL',
       (SELECT count(*) FROM (
            SELECT f.order_id
            FROM order_facts f JOIN (SELECT order_id, sum(payment_value) AS paid FROM payments GROUP BY 1) p USING (order_id)
            WHERE f.gmv IS NOT NULL AND abs(p.paid - f.gmv) > 1)),
       'accepted: vouchers and interest on instalments; revenue uses items + freight'
UNION ALL
SELECT 'orders with more than one review',
       (SELECT count(*) FROM (SELECT order_id FROM reviews GROUP BY 1 HAVING count(*) > 1)),
       'accepted: the latest review is kept'
UNION ALL
SELECT 'review_id used on more than one order',
       (SELECT count(*) FROM (SELECT review_id FROM reviews GROUP BY 1 HAVING count(DISTINCT order_id) > 1)),
       'accepted: one survey can cover several orders; reviews are always joined on order_id'
UNION ALL
SELECT 'review score outside 1-5',
       (SELECT count(*) FROM reviews WHERE review_score NOT BETWEEN 1 AND 5),
       'domain';
