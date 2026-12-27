-- Zippto Night Owl: all 12 business questions.
-- Run from project root with DuckDB. Requires the validated Parquet created
-- by notebooks/02_data_cleaning.ipynb and the original source files locally.
-- Refunds are event-time adjustments; cost-sheet contribution uses delivered
-- orders only. Operating calendar: 56 nights, 2026-09-28 through 2026-11-22.
SET TimeZone = 'Asia/Kolkata';
CREATE OR REPLACE VIEW transactions AS
SELECT * FROM read_parquet('data/cleaned/transactions_clean.parquet');
CREATE OR REPLACE VIEW raw_orders AS
SELECT * FROM read_csv_auto('data/raw/orders.csv', all_varchar=true);
CREATE OR REPLACE VIEW post_launch AS
SELECT * FROM transactions WHERE period = 'Post-launch';
CREATE OR REPLACE VIEW post_delivered AS
SELECT * FROM post_launch WHERE status = 'DELIVERED';
CREATE OR REPLACE VIEW rider_costs AS
SELECT * FROM read_csv_auto('data/raw/cost_rider_by_hour.csv');
CREATE OR REPLACE VIEW stores_ref AS
SELECT * FROM read_csv_auto('data/raw/stores.csv');
CREATE OR REPLACE VIEW cost_parameters AS
SELECT * FROM read_json_auto('data/raw/cost_sheet.json');
CREATE OR REPLACE VIEW experiment_assignment AS
SELECT * FROM read_csv_auto('data/raw/experiment_assignment.csv');

CREATE OR REPLACE VIEW order_economics AS
WITH base AS (
    SELECT t.*,
        p.gross_margin_on_goods * (t.gmv - t.discount) + t.delivery_fee AS net_revenue,
        r.rider_cost_per_order AS rider_cost,
        p.packaging_cost_per_order AS packaging_cost
    FROM post_delivered t
    LEFT JOIN rider_costs r ON t.order_hour = r.hour
    CROSS JOIN cost_parameters p
)
SELECT *, net_revenue - rider_cost - packaging_cost AS cm_before_store
FROM base;

CREATE OR REPLACE VIEW store_night_calendar AS
WITH dates AS (
    SELECT CAST(d AS DATE) AS night_date
    FROM generate_series(DATE '2026-09-28', DATE '2026-11-22', INTERVAL 1 DAY) AS g(d)
)
SELECT s.store_id, s.city, d.night_date,
       p.night_store_cost_per_store_per_night_inr AS night_store_cost
FROM stores_ref s CROSS JOIN dates d CROSS JOIN cost_parameters p
WHERE CAST(s.night_enabled AS BOOLEAN);

CREATE OR REPLACE VIEW store_night_economics AS
WITH demand AS (
    SELECT store_id, order_date, COUNT(*) AS night_orders
    FROM order_economics WHERE hour_band = 'Night'
    GROUP BY store_id, order_date
)
SELECT c.*, COALESCE(d.night_orders, 0) AS night_orders
FROM store_night_calendar c LEFT JOIN demand d
ON c.store_id = d.store_id AND c.night_date = d.order_date;

CREATE OR REPLACE VIEW economics_components AS
SELECT city, hour_band, COUNT(*) AS orders, SUM(gmv) AS gross_gmv,
       SUM(discount) AS discounts, SUM(delivery_fee) AS delivery_fees,
       SUM(net_revenue) AS net_revenue, SUM(rider_cost) AS rider_cost,
       SUM(packaging_cost) AS packaging_cost, 0.0 AS night_store_cost
FROM order_economics GROUP BY city, hour_band
UNION ALL
SELECT city, 'Night', 0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
       SUM(night_store_cost)
FROM store_night_calendar GROUP BY city;

CREATE OR REPLACE VIEW city_band_economics AS
SELECT city, hour_band, SUM(orders) AS orders, SUM(gross_gmv) AS gross_gmv,
       SUM(discounts) AS discounts, SUM(delivery_fees) AS delivery_fees,
       SUM(net_revenue) AS net_revenue, SUM(rider_cost) AS rider_cost,
       SUM(packaging_cost) AS packaging_cost, SUM(night_store_cost) AS night_store_cost,
       SUM(net_revenue)-SUM(rider_cost)-SUM(packaging_cost)-SUM(night_store_cost)
         AS contribution_margin
FROM economics_components GROUP BY city, hour_band;

CREATE OR REPLACE VIEW night_customer_counts AS
SELECT customer_id, COUNT(*) AS night_orders
FROM post_delivered WHERE hour_band = 'Night' GROUP BY customer_id;

CREATE OR REPLACE VIEW experiment_user_night AS
SELECT e.customer_id, e.experiment_group, COALESCE(n.night_orders, 0) AS night_orders
FROM experiment_assignment e
LEFT JOIN night_customer_counts n ON e.customer_id = n.customer_id;

CREATE OR REPLACE VIEW experiment_frequency AS
SELECT experiment_group, COUNT(*) AS assigned_users,
       SUM(night_orders) AS night_orders, AVG(night_orders) AS orders_per_user
FROM experiment_user_night GROUP BY experiment_group;

-- Q01: delivered orders, all 16 weeks
SELECT COUNT(*) AS delivered_orders
FROM transactions WHERE status = 'DELIVERED';

-- Q02: ranked city net GMV since launch (refund event-time adjustment)
SELECT city, ROUND(SUM(net_gmv), 2) AS net_gmv,
       RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS city_rank
FROM post_launch GROUP BY city ORDER BY city_rank;

-- Q03: night order share
SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE hour_band = 'Night')
       / COUNT(*), 2) AS night_share_pct
FROM post_delivered;

-- Q04: AOV by hour band
SELECT hour_band, ROUND(AVG(gmv), 2) AS aov
FROM post_delivered GROUP BY hour_band ORDER BY hour_band;

-- Q05: on-time order percentage by hour band
SELECT hour_band, ROUND(100.0 * COUNT(*) FILTER (WHERE on_time)
       / COUNT(*), 2) AS on_time_pct
FROM post_delivered GROUP BY hour_band ORDER BY hour_band;

-- Q06: contribution margin per delivered order, including fixed costs
SELECT hour_band, ROUND(SUM(contribution_margin)
       / NULLIF(SUM(orders), 0), 2) AS margin_per_order
FROM city_band_economics GROUP BY hour_band ORDER BY hour_band;

-- Q07: city with most negative contribution margin per night order
SELECT city, ROUND(contribution_margin / NULLIF(orders, 0), 2) AS margin_per_order
FROM city_band_economics WHERE hour_band = 'Night' AND orders > 0
ORDER BY contribution_margin / orders ASC;

-- Q08: night repeat rate among customers who ordered at night
SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE night_orders >= 2)
       / COUNT(*), 2) AS repeat_pct
FROM night_customer_counts;

-- Q09: refund amount / delivered GMV, by recorded event hour band
SELECT hour_band, ROUND(100.0 * SUM(refund_amount)
       / NULLIF(SUM(delivered_gmv), 0), 2) AS refund_pct
FROM post_launch GROUP BY hour_band ORDER BY hour_band;

-- Q10: confirmed excess rows; validated normalized duplicate IDs first
SELECT COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_rows_removed
FROM raw_orders;

-- Q11: UTC rows before any filtering
SELECT COUNT(*) AS raw_utc_rows
FROM raw_orders WHERE created_at LIKE '%Z';

-- Q12: ITT night orders per assigned user and relative lift
SELECT experiment_group, assigned_users, night_orders, orders_per_user,
       ROUND(100.0 * (orders_per_user / NULLIF(MAX(
           CASE WHEN experiment_group = 'control' THEN orders_per_user END
       ) OVER (), 0) - 1), 2) AS lift_vs_control_pct
FROM experiment_frequency ORDER BY experiment_group;

-- Supporting M2 full city x hour-band economics table
SELECT *, ROUND(contribution_margin / NULLIF(orders, 0), 2) AS margin_per_order
FROM city_band_economics ORDER BY city, hour_band;

-- Supporting fixed cost reconciliation
SELECT city, COUNT(*) AS scheduled_store_nights,
       COUNT(*) FILTER (WHERE night_orders = 0) AS zero_order_nights,
       SUM(night_orders) AS night_orders, SUM(night_store_cost) AS fixed_cost
FROM store_night_economics GROUP BY city ORDER BY city;
