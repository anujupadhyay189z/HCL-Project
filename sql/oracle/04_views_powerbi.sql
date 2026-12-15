-- =============================================================================
-- Project 7: Credit Card Transaction and Fraud Pattern Analysis
-- File: 04_views_powerbi.sql
-- Purpose: Consumption Views for Power BI Flagged-Transaction & KPI Dashboards
-- =============================================================================

-- 1. Flagged & Enriched Transaction View (Power BI Drill-Down Table)
CREATE OR REPLACE VIEW VW_PBI_FLAGGED_TRANSACTIONS AS
SELECT
    f.transaction_id,
    f.txn_timestamp,
    d.full_date,
    d.month_name,
    d.day_name,
    d.is_weekend,
    f.txn_hour,
    f.card_id,
    ca.card_network,
    ca.card_type,
    ca.credit_limit,
    f.customer_id,
    cu.customer_segment,
    cu.income_band,
    cu.home_city,
    cu.home_region,
    f.merchant_id,
    m.merchant_name,
    f.merchant_category,
    m.merchant_risk_tier,
    f.city,
    f.country_code,
    f.region,
    f.channel,
    f.is_card_present,
    f.amount,
    f.txns_in_10min,
    f.spend_in_10min,
    f.seconds_since_prev_txn,
    f.distance_from_prev_km,
    f.implied_speed_kmh,
    f.z_score_card,
    f.rule_velocity_burst,
    f.rule_duplicate_swipe,
    f.rule_impossible_travel,
    f.rule_amount_outlier,
    f.rule_midnight_high_risk,
    f.rules_triggered_count,
    f.is_flagged,
    f.risk_score,
    f.risk_tier,
    f.triggered_rules_label,
    f.is_fraud,
    f.fraud_pattern,
    CASE
        WHEN f.is_flagged = 1 AND f.is_fraud = 1 THEN 'True Positive (Caught Fraud)'
        WHEN f.is_flagged = 1 AND f.is_fraud = 0 THEN 'False Positive (False Alert)'
        WHEN f.is_flagged = 0 AND f.is_fraud = 1 THEN 'False Negative (Missed Fraud)'
        ELSE 'True Negative (Legit Cleared)'
    END AS confusion_outcome
FROM FACT_TRANSACTIONS f
JOIN DIM_DATE d      ON f.date_key = d.date_key
JOIN DIM_CARD ca     ON f.card_id = ca.card_id
JOIN DIM_CUSTOMER cu ON f.customer_id = cu.customer_id
JOIN DIM_MERCHANT m  ON f.merchant_id = m.merchant_id;

-- 2. Executive Fraud KPI Summary View
CREATE OR REPLACE VIEW VW_PBI_FRAUD_KPI_SUMMARY AS
SELECT
    COUNT(*)                                                                AS total_transactions,
    ROUND(SUM(amount), 2)                                                   AS total_spend_usd,
    SUM(is_fraud)                                                           AS labelled_fraud_txns,
    ROUND(SUM(CASE WHEN is_fraud = 1 THEN amount ELSE 0 END), 2)            AS labelled_fraud_usd,
    ROUND(100.0 * AVG(is_fraud), 3)                                         AS fraud_rate_pct,
    SUM(is_flagged)                                                         AS flagged_txns,
    ROUND(SUM(CASE WHEN is_flagged = 1 THEN amount ELSE 0 END), 2)          AS flagged_amount_usd,
    SUM(CASE WHEN is_flagged = 1 AND is_fraud = 1 THEN 1 ELSE 0 END)        AS true_positives,
    SUM(CASE WHEN is_flagged = 1 AND is_fraud = 0 THEN 1 ELSE 0 END)        AS false_positives,
    SUM(CASE WHEN is_flagged = 0 AND is_fraud = 1 THEN 1 ELSE 0 END)        AS false_negatives,
    ROUND(
        100.0 * SUM(CASE WHEN is_flagged = 1 AND is_fraud = 1 THEN 1 ELSE 0 END)
        / NULLIF(SUM(is_flagged), 0), 2
    ) AS precision_pct,
    ROUND(
        100.0 * SUM(CASE WHEN is_flagged = 1 AND is_fraud = 1 THEN 1 ELSE 0 END)
        / NULLIF(SUM(is_fraud), 0), 2
    ) AS recall_pct
FROM FACT_TRANSACTIONS;

-- 3. Rule-by-Rule Effectiveness View
CREATE OR REPLACE VIEW VW_PBI_RULE_EFFECTIVENESS AS
SELECT 'R1: Velocity Burst' AS rule_name,
       SUM(rule_velocity_burst) AS flagged_cnt,
       SUM(CASE WHEN rule_velocity_burst = 1 AND is_fraud = 1 THEN 1 ELSE 0 END) AS tp_cnt,
       ROUND(100.0 * SUM(CASE WHEN rule_velocity_burst = 1 AND is_fraud = 1 THEN 1 ELSE 0 END) / NULLIF(SUM(rule_velocity_burst), 0), 2) AS precision_pct,
       ROUND(100.0 * SUM(CASE WHEN rule_velocity_burst = 1 AND is_fraud = 1 THEN 1 ELSE 0 END) / NULLIF(SUM(is_fraud), 0), 2) AS recall_pct
FROM FACT_TRANSACTIONS
UNION ALL
SELECT 'R2: Duplicate Swipe',
       SUM(rule_duplicate_swipe),
       SUM(CASE WHEN rule_duplicate_swipe = 1 AND is_fraud = 1 THEN 1 ELSE 0 END),
       ROUND(100.0 * SUM(CASE WHEN rule_duplicate_swipe = 1 AND is_fraud = 1 THEN 1 ELSE 0 END) / NULLIF(SUM(rule_duplicate_swipe), 0), 2),
       ROUND(100.0 * SUM(CASE WHEN rule_duplicate_swipe = 1 AND is_fraud = 1 THEN 1 ELSE 0 END) / NULLIF(SUM(is_fraud), 0), 2)
FROM FACT_TRANSACTIONS
UNION ALL
SELECT 'R3: Impossible Travel',
       SUM(rule_impossible_travel),
       SUM(CASE WHEN rule_impossible_travel = 1 AND is_fraud = 1 THEN 1 ELSE 0 END),
       ROUND(100.0 * SUM(CASE WHEN rule_impossible_travel = 1 AND is_fraud = 1 THEN 1 ELSE 0 END) / NULLIF(SUM(rule_impossible_travel), 0), 2),
       ROUND(100.0 * SUM(CASE WHEN rule_impossible_travel = 1 AND is_fraud = 1 THEN 1 ELSE 0 END) / NULLIF(SUM(is_fraud), 0), 2)
FROM FACT_TRANSACTIONS
UNION ALL
SELECT 'R4: High-Value Outlier',
       SUM(rule_amount_outlier),
       SUM(CASE WHEN rule_amount_outlier = 1 AND is_fraud = 1 THEN 1 ELSE 0 END),
       ROUND(100.0 * SUM(CASE WHEN rule_amount_outlier = 1 AND is_fraud = 1 THEN 1 ELSE 0 END) / NULLIF(SUM(rule_amount_outlier), 0), 2),
       ROUND(100.0 * SUM(CASE WHEN rule_amount_outlier = 1 AND is_fraud = 1 THEN 1 ELSE 0 END) / NULLIF(SUM(is_fraud), 0), 2)
FROM FACT_TRANSACTIONS
UNION ALL
SELECT 'R5: Midnight High-Risk CNP',
       SUM(rule_midnight_high_risk),
       SUM(CASE WHEN rule_midnight_high_risk = 1 AND is_fraud = 1 THEN 1 ELSE 0 END),
       ROUND(100.0 * SUM(CASE WHEN rule_midnight_high_risk = 1 AND is_fraud = 1 THEN 1 ELSE 0 END) / NULLIF(SUM(rule_midnight_high_risk), 0), 2),
       ROUND(100.0 * SUM(CASE WHEN rule_midnight_high_risk = 1 AND is_fraud = 1 THEN 1 ELSE 0 END) / NULLIF(SUM(is_fraud), 0), 2)
FROM FACT_TRANSACTIONS;

-- 4. Daily & Hourly Fraud Pattern Views
CREATE OR REPLACE VIEW VW_PBI_DAILY_FRAUD_TREND AS
SELECT
    d.full_date,
    d.month_name,
    COUNT(*) AS total_txns,
    SUM(f.is_fraud) AS labelled_fraud,
    SUM(f.is_flagged) AS flagged_txns,
    ROUND(SUM(f.amount), 2) AS total_spend_usd,
    ROUND(SUM(CASE WHEN f.is_fraud = 1 THEN f.amount ELSE 0 END), 2) AS fraud_exposure_usd
FROM FACT_TRANSACTIONS f
JOIN DIM_DATE d ON f.date_key = d.date_key
GROUP BY d.full_date, d.month_name;

CREATE OR REPLACE VIEW VW_PBI_HOURLY_MIDNIGHT_PATTERN AS
SELECT
    txn_hour,
    COUNT(*) AS total_txns,
    SUM(is_fraud) AS labelled_fraud,
    SUM(is_flagged) AS flagged_txns,
    ROUND(100.0 * AVG(is_fraud), 3) AS hourly_fraud_rate_pct
FROM FACT_TRANSACTIONS
GROUP BY txn_hour
ORDER BY txn_hour;
