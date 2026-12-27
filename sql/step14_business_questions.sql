
-- Zippto Night Owl
-- Run from the project root.

CREATE OR REPLACE VIEW transactions AS
SELECT *
FROM read_parquet('data/cleaned/transactions_clean.parquet');

CREATE OR REPLACE VIEW post_launch AS
SELECT *
FROM transactions
WHERE period = 'Post-launch';

CREATE OR REPLACE VIEW post_delivered AS
SELECT *
FROM post_launch
WHERE status = 'DELIVERED';

-- Q02 - Net GMV by city
SELECT
    city,
    ROUND(SUM(delivered_gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_amount), 2) AS total_refunds,
    ROUND(SUM(net_gmv), 2) AS net_gmv,
    RANK() OVER (
        ORDER BY SUM(net_gmv) DESC
    ) AS city_rank
FROM post_launch
GROUP BY city
ORDER BY city_rank;

-- Q04 - Average order value
SELECT
    hour_band,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS total_gmv,
    ROUND(AVG(gmv), 2) AS average_order_value
FROM post_delivered
GROUP BY hour_band
ORDER BY hour_band;

-- Q05 - On-time percentage
SELECT
    hour_band,
    COUNT(*) AS delivered_orders,

    COUNT(*) FILTER (
        WHERE on_time = TRUE
    ) AS on_time_orders,

    ROUND(
        100.0 *
        COUNT(*) FILTER (WHERE on_time = TRUE)
        / COUNT(*),
        2
    ) AS on_time_percentage

FROM post_delivered
GROUP BY hour_band
ORDER BY hour_band;

-- Q08 - Night repeat rate
WITH night_customers AS (
    SELECT
        customer_id,
        COUNT(*) AS night_orders
    FROM post_delivered
    WHERE hour_band = 'Night'
    GROUP BY customer_id
)

SELECT
    COUNT(*) AS total_night_customers,

    COUNT(*) FILTER (
        WHERE night_orders >= 2
    ) AS repeat_customers,

    ROUND(
        100.0 *
        COUNT(*) FILTER (WHERE night_orders >= 2)
        / COUNT(*),
        2
    ) AS repeat_rate_percentage

FROM night_customers;

-- Q09 - Refund rate
SELECT
    hour_band,
    ROUND(SUM(delivered_gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_amount), 2) AS refunded_gmv,

    ROUND(
        100.0 * SUM(refund_amount)
        / NULLIF(SUM(delivered_gmv), 0),
        2
    ) AS refund_rate_percentage

FROM post_launch
GROUP BY hour_band
ORDER BY hour_band;
