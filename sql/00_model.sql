-- Base views over the Parquet files, with types fixed, and one row-per-order fact table.
-- ${DATA} is replaced by the runner with the data folder.

CREATE OR REPLACE VIEW orders AS
SELECT order_id,
       customer_id,
       order_status,
       CAST(order_purchase_timestamp AS TIMESTAMP)       AS purchased_at,
       CAST(order_approved_at AS TIMESTAMP)              AS approved_at,
       CAST(order_delivered_carrier_date AS TIMESTAMP)   AS shipped_at,
       CAST(order_delivered_customer_date AS TIMESTAMP)  AS delivered_at,
       CAST(order_estimated_delivery_date AS TIMESTAMP)  AS estimated_at
FROM read_parquet('${DATA}/orders.parquet');

CREATE OR REPLACE VIEW order_items AS
SELECT order_id, order_item_id, product_id, seller_id,
       CAST(shipping_limit_date AS TIMESTAMP) AS ship_deadline,
       CAST(price AS DECIMAL(12, 2)) AS price, CAST(freight_value AS DECIMAL(12, 2)) AS freight
FROM read_parquet('${DATA}/order_items.parquet');

CREATE OR REPLACE VIEW payments AS
SELECT order_id, payment_sequential, payment_type, payment_installments,
       CAST(payment_value AS DECIMAL(12, 2)) AS payment_value
FROM read_parquet('${DATA}/payments.parquet');

CREATE OR REPLACE VIEW reviews AS
SELECT review_id, order_id, review_score,
       CAST(review_creation_date AS TIMESTAMP) AS created_at,
       CAST(review_answer_timestamp AS TIMESTAMP) AS answered_at
FROM read_parquet('${DATA}/reviews.parquet');

CREATE OR REPLACE VIEW customers AS SELECT * FROM read_parquet('${DATA}/customers.parquet');
CREATE OR REPLACE VIEW sellers   AS SELECT * FROM read_parquet('${DATA}/sellers.parquet');
CREATE OR REPLACE VIEW products  AS
SELECT p.product_id,
       coalesce(t.product_category_name_english, p.product_category_name, 'unknown') AS category,
       p.product_weight_g
FROM read_parquet('${DATA}/products.parquet') p
LEFT JOIN read_parquet('${DATA}/category_translation.parquet') t USING (product_category_name);

-- Some orders have more than one review. Keep the most recent answer, so each order counts once.
CREATE OR REPLACE VIEW order_review AS
SELECT order_id, review_score, created_at AS survey_sent_at, answered_at
FROM reviews
QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY answered_at DESC, review_id) = 1;

CREATE OR REPLACE VIEW order_facts AS
WITH items AS (
    SELECT order_id,
           count(*)                  AS n_items,
           count(DISTINCT seller_id) AS n_sellers,
           any_value(seller_id)      AS seller_id,     -- meaningful only when n_sellers = 1
           sum(price)                AS item_value,
           sum(freight)              AS freight_value,
           max(ship_deadline)        AS ship_deadline
    FROM order_items
    GROUP BY order_id
)
SELECT o.order_id,
       c.customer_unique_id,
       c.customer_state,
       o.order_status,
       o.purchased_at,
       date_trunc('month', o.purchased_at)                    AS purchase_month,
       o.shipped_at,
       o.delivered_at,
       o.estimated_at,
       i.ship_deadline,
       date_diff('day', o.purchased_at, o.delivered_at)       AS days_to_deliver,
       date_diff('day', CAST(o.estimated_at AS DATE), CAST(o.delivered_at AS DATE)) AS days_late,
       date_diff('day', CAST(o.purchased_at AS DATE), CAST(o.estimated_at AS DATE)) AS promised_days,
       i.n_items, i.n_sellers, i.seller_id, i.item_value, i.freight_value,
       i.item_value + i.freight_value                         AS gmv,
       r.review_score,
       r.survey_sent_at,
       r.answered_at
FROM orders o
JOIN customers c USING (customer_id)
LEFT JOIN items i USING (order_id)
LEFT JOIN order_review r USING (order_id);

-- Delivered orders with a delivery date: the population for every delivery and review question.
CREATE OR REPLACE VIEW delivered AS
SELECT *,
       days_late > 0                                                  AS is_late,
       CAST(survey_sent_at AS DATE) < CAST(delivered_at AS DATE)      AS surveyed_before_delivery
FROM order_facts
WHERE order_status = 'delivered' AND delivered_at IS NOT NULL;
