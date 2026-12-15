-- =============================================================================
-- Executable SQLite 3.45+ Verification Queries
-- Mirrors Oracle SQL Window Function Logic in sql/oracle/03_fraud_velocity_queries.sql
-- =============================================================================

-- 1. Rolling 10-minute (600s) Velocity Check & LAG Window Functions
WITH sql_window_calc AS (
    SELECT
        f.transaction_id,
        f.card_id,
        f.txn_timestamp,
        f.txn_epoch_sec,
        f.txn_hour,
        f.merchant_id,
        f.merchant_category,
        m.merchant_risk_tier,
        f.country_code,
        f.amount,
        f.is_card_present,
        f.is_fraud,
        -- Equivalent to Oracle RANGE BETWEEN INTERVAL '10' MINUTE PRECEDING AND CURRENT ROW
        COUNT(*) OVER (
            PARTITION BY f.card_id
            ORDER BY f.txn_epoch_sec
            RANGE BETWEEN 600 PRECEDING AND CURRENT ROW
        ) AS sql_txns_in_10min,
        ROUND(SUM(f.amount) OVER (
            PARTITION BY f.card_id
            ORDER BY f.txn_epoch_sec
            RANGE BETWEEN 600 PRECEDING AND CURRENT ROW
        ), 2) AS sql_spend_in_10min,
        LAG(f.txn_epoch_sec) OVER (PARTITION BY f.card_id ORDER BY f.txn_timestamp, f.transaction_id) AS prev_epoch,
        LAG(f.merchant_id)   OVER (PARTITION BY f.card_id ORDER BY f.txn_timestamp, f.transaction_id) AS prev_merchant_id,
        LAG(f.amount)        OVER (PARTITION BY f.card_id ORDER BY f.txn_timestamp, f.transaction_id) AS prev_amount,
        LAG(f.country_code)  OVER (PARTITION BY f.card_id ORDER BY f.txn_timestamp, f.transaction_id) AS prev_country,
        LAG(f.is_card_present) OVER (PARTITION BY f.card_id ORDER BY f.txn_timestamp, f.transaction_id) AS prev_card_present
    FROM fact_transactions f
    JOIN dim_merchant m ON f.merchant_id = m.merchant_id
)
SELECT
    transaction_id,
    card_id,
    txn_timestamp,
    sql_txns_in_10min,
    sql_spend_in_10min,
    CASE WHEN sql_txns_in_10min >= 3 THEN 1 ELSE 0 END AS sql_r1_velocity,
    CASE WHEN merchant_id = prev_merchant_id
          AND amount = prev_amount
          AND (txn_epoch_sec - prev_epoch) <= 120
         THEN 1 ELSE 0 END AS sql_r2_duplicate,
    CASE WHEN txn_hour BETWEEN 0 AND 4
          AND is_card_present = 0
          AND amount >= 250.0
          AND merchant_risk_tier = 'High'
         THEN 1 ELSE 0 END AS sql_r5_midnight,
    is_fraud
FROM sql_window_calc;
