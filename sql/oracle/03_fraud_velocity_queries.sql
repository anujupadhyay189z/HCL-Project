-- =============================================================================
-- Project 7: Credit Card Transaction and Fraud Pattern Analysis
-- File: 03_fraud_velocity_queries.sql
-- Purpose: Oracle SQL Analytical Window Functions for Velocity Checks,
--          Duplicate Swipes, Impossible Travel, Z-Score Outliers,
--          Midnight Edge Cases & Flagged-vs-Labelled Precision/Recall Audit
-- =============================================================================

-- -----------------------------------------------------------------------------
-- QUERY 1: Real-Time Window Velocity Check (10-Min Rolling Burst per Card)
-- Uses RANGE BETWEEN INTERVAL '10' MINUTE PRECEDING AND CURRENT ROW so
-- midnight date boundaries (23:55 -> 00:04) are handled seamlessly!
-- -----------------------------------------------------------------------------
WITH velocity_metrics AS (
    SELECT
        f.transaction_id,
        f.card_id,
        f.txn_timestamp,
        f.amount,
        f.merchant_category,
        f.is_fraud,
        COUNT(*) OVER (
            PARTITION BY f.card_id
            ORDER BY f.txn_timestamp
            RANGE BETWEEN INTERVAL '10' MINUTE PRECEDING AND CURRENT ROW
        ) AS sql_txns_in_10min,
        SUM(f.amount) OVER (
            PARTITION BY f.card_id
            ORDER BY f.txn_timestamp
            RANGE BETWEEN INTERVAL '10' MINUTE PRECEDING AND CURRENT ROW
        ) AS sql_spend_in_10min
    FROM FACT_TRANSACTIONS f
)
SELECT
    transaction_id,
    card_id,
    TO_CHAR(txn_timestamp, 'YYYY-MM-DD HH24:MI:SS') AS txn_time,
    amount,
    sql_txns_in_10min,
    ROUND(sql_spend_in_10min, 2) AS sql_spend_in_10min,
    is_fraud
FROM velocity_metrics
WHERE sql_txns_in_10min >= 3
ORDER BY sql_txns_in_10min DESC, txn_timestamp DESC
FETCH FIRST 25 ROWS ONLY;


-- -----------------------------------------------------------------------------
-- QUERY 2: Midnight Crossing Edge-Case Verification
-- Explicitly confirms rolling 10-min bursts spanning 23:50 to 00:10
-- -----------------------------------------------------------------------------
WITH midnight_seq AS (
    SELECT
        f.transaction_id,
        f.card_id,
        f.txn_timestamp,
        LAG(f.txn_timestamp) OVER (
            PARTITION BY f.card_id ORDER BY f.txn_timestamp, f.transaction_id
        ) AS prev_ts,
        COUNT(*) OVER (
            PARTITION BY f.card_id
            ORDER BY f.txn_timestamp
            RANGE BETWEEN INTERVAL '10' MINUTE PRECEDING AND CURRENT ROW
        ) AS sql_txns_in_10min,
        f.amount,
        f.is_fraud
    FROM FACT_TRANSACTIONS f
)
SELECT
    transaction_id,
    card_id,
    TO_CHAR(prev_ts, 'YYYY-MM-DD HH24:MI:SS') AS prev_txn_time,
    TO_CHAR(txn_timestamp, 'YYYY-MM-DD HH24:MI:SS') AS curr_txn_time,
    ROUND((CAST(txn_timestamp AS DATE) - CAST(prev_ts AS DATE)) * 86400) AS sec_gap,
    sql_txns_in_10min,
    amount,
    is_fraud
FROM midnight_seq
WHERE sql_txns_in_10min >= 3
  AND TO_CHAR(prev_ts, 'HH24') = '23'
  AND TO_CHAR(txn_timestamp, 'HH24') = '00'
ORDER BY txn_timestamp;


-- -----------------------------------------------------------------------------
-- QUERY 3: Complete SQL Fraud Rule Engine (All 5 Rules via Window Functions)
-- Computes R1 Velocity, R2 Duplicate Swipe, R3 Impossible Travel,
-- R4 Card Z-Score Outlier, and R5 Midnight High-Risk CNP directly in Oracle SQL
-- -----------------------------------------------------------------------------
WITH card_lag_and_stats AS (
    SELECT
        f.transaction_id,
        f.card_id,
        f.txn_timestamp,
        f.txn_hour,
        f.merchant_id,
        f.merchant_category,
        m.merchant_risk_tier,
        f.country_code,
        f.latitude,
        f.longitude,
        f.amount,
        f.is_card_present,
        f.is_fraud,
        -- Rolling 10-min count
        COUNT(*) OVER (
            PARTITION BY f.card_id
            ORDER BY f.txn_timestamp
            RANGE BETWEEN INTERVAL '10' MINUTE PRECEDING AND CURRENT ROW
        ) AS sql_txns_10m,
        -- Previous transaction attributes via LAG
        LAG(f.txn_timestamp) OVER (PARTITION BY f.card_id ORDER BY f.txn_timestamp, f.transaction_id) AS prev_ts,
        LAG(f.merchant_id)   OVER (PARTITION BY f.card_id ORDER BY f.txn_timestamp, f.transaction_id) AS prev_merchant_id,
        LAG(f.amount)        OVER (PARTITION BY f.card_id ORDER BY f.txn_timestamp, f.transaction_id) AS prev_amount,
        LAG(f.country_code)    OVER (PARTITION BY f.card_id ORDER BY f.txn_timestamp, f.transaction_id) AS prev_country,
        LAG(f.is_card_present) OVER (PARTITION BY f.card_id ORDER BY f.txn_timestamp, f.transaction_id) AS prev_card_present,
        LAG(f.latitude)        OVER (PARTITION BY f.card_id ORDER BY f.txn_timestamp, f.transaction_id) AS prev_lat,
        LAG(f.longitude)     OVER (PARTITION BY f.card_id ORDER BY f.txn_timestamp, f.transaction_id) AS prev_lon,
        -- Card-level baseline mean & stddev
        AVG(f.amount)    OVER (PARTITION BY f.card_id) AS card_avg_amt,
        STDDEV(f.amount) OVER (PARTITION BY f.card_id) AS card_std_amt
    FROM FACT_TRANSACTIONS f
    JOIN DIM_MERCHANT m ON f.merchant_id = m.merchant_id
),
rule_eval AS (
    SELECT
        c.*,
        NVL(ROUND((CAST(c.txn_timestamp AS DATE) - CAST(c.prev_ts AS DATE)) * 86400), 999999) AS sec_since_prev,
        CASE WHEN c.sql_txns_10m >= 3 THEN 1 ELSE 0 END AS sql_r1_velocity,
        CASE WHEN c.merchant_id = c.prev_merchant_id
              AND c.amount = c.prev_amount
              AND (CAST(c.txn_timestamp AS DATE) - CAST(c.prev_ts AS DATE)) * 86400 <= 120
             THEN 1 ELSE 0 END AS sql_r2_duplicate,
        CASE WHEN c.prev_country IS NOT NULL
              AND c.is_card_present = 1
              AND c.prev_card_present = 1
              AND (CAST(c.txn_timestamp AS DATE) - CAST(c.prev_ts AS DATE)) * 86400 <= 3600
              AND c.country_code <> c.prev_country
             THEN 1 ELSE 0 END AS sql_r3_geo_hop,
        CASE WHEN c.amount >= 500
              AND ((c.amount - c.card_avg_amt) / GREATEST(NVL(c.card_std_amt, 0), 15)) >= 3.0
             THEN 1 ELSE 0 END AS sql_r4_zscore_outlier,
        CASE WHEN c.txn_hour BETWEEN 0 AND 4
              AND c.is_card_present = 0
              AND c.amount >= 250
              AND c.merchant_risk_tier = 'High'
             THEN 1 ELSE 0 END AS sql_r5_midnight_cnp
    FROM card_lag_and_stats c
),
combined_flags AS (
    SELECT
        r.*,
        CASE WHEN (sql_r1_velocity + sql_r2_duplicate + sql_r3_geo_hop + sql_r4_zscore_outlier + sql_r5_midnight_cnp) >= 1
             THEN 1 ELSE 0 END AS sql_is_flagged
    FROM rule_eval r
)
-- -----------------------------------------------------------------------------
-- QUERY 4: Flagged vs Labelled Fraud Confusion Matrix, Precision & Recall
-- -----------------------------------------------------------------------------
SELECT
    COUNT(*)                                                                  AS total_transactions,
    SUM(is_fraud)                                                             AS labelled_fraud,
    SUM(sql_is_flagged)                                                       AS sql_flagged_count,
    SUM(CASE WHEN sql_is_flagged = 1 AND is_fraud = 1 THEN 1 ELSE 0 END)      AS true_positives,
    SUM(CASE WHEN sql_is_flagged = 1 AND is_fraud = 0 THEN 1 ELSE 0 END)      AS false_positives,
    SUM(CASE WHEN sql_is_flagged = 0 AND is_fraud = 1 THEN 1 ELSE 0 END)      AS false_negatives,
    ROUND(
        100.0 * SUM(CASE WHEN sql_is_flagged = 1 AND is_fraud = 1 THEN 1 ELSE 0 END)
        / NULLIF(SUM(sql_is_flagged), 0), 2
    ) AS precision_pct,
    ROUND(
        100.0 * SUM(CASE WHEN sql_is_flagged = 1 AND is_fraud = 1 THEN 1 ELSE 0 END)
        / NULLIF(SUM(is_fraud), 0), 2
    ) AS recall_pct
FROM combined_flags;
