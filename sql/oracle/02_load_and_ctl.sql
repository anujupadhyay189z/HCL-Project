-- =============================================================================
-- Project 7: Credit Card Transaction and Fraud Pattern Analysis
-- File: 02_load_and_ctl.sql
-- Purpose: Idempotent Staging -> Quarantine -> Star Schema MERGE Load in Oracle
-- Note: Use SQL*Loader (`sqlldr userid=... control=fact_transactions.ctl`) OR
--       `python src/load_to_oracle.py` to populate STG_TRANSACTIONS & dimensions.
-- =============================================================================

-- 1. Quarantine invalid staging records (orphan cards, non-positive amounts)
INSERT INTO DQ_QUARANTINE (transaction_id, card_id, amount, txn_timestamp_str, quarantine_reason)
SELECT
    s.transaction_id,
    s.card_id,
    s.amount,
    s.txn_timestamp_str,
    CASE
        WHEN c.card_id IS NULL THEN 'ORPHAN_CARD_ID'
        WHEN s.amount < 0      THEN 'NEGATIVE_AMOUNT'
        WHEN s.amount = 0      THEN 'ZERO_AMOUNT'
        ELSE 'INVALID_TIMESTAMP'
    END AS quarantine_reason
FROM STG_TRANSACTIONS s
LEFT JOIN DIM_CARD c ON s.card_id = c.card_id
WHERE c.card_id IS NULL
   OR s.amount <= 0
   OR s.txn_timestamp_str IS NULL;

-- 2. Deduplicate staging and upsert valid rows into FACT_TRANSACTIONS
MERGE INTO FACT_TRANSACTIONS tgt
USING (
    WITH ranked_stg AS (
        SELECT
            s.transaction_id,
            COALESCE(
                TO_TIMESTAMP(TRIM(s.txn_timestamp_str), 'YYYY-MM-DD HH24:MI:SS'),
                TO_TIMESTAMP(TRIM(s.txn_timestamp_str), 'DD/MM/YYYY HH24:MI:SS')
            ) AS txn_timestamp,
            s.card_id,
            s.customer_id,
            s.merchant_id,
            COALESCE(s.merchant_category, m.merchant_category) AS merchant_category,
            COALESCE(s.city, m.city) AS city,
            COALESCE(TRIM(s.country_code), m.country_code) AS country_code,
            COALESCE(s.region, m.region) AS region,
            COALESCE(s.latitude, m.latitude) AS latitude,
            COALESCE(s.longitude, m.longitude) AS longitude,
            s.amount,
            COALESCE(TRIM(s.currency), 'USD') AS currency,
            INITCAP(TRIM(s.channel)) AS channel,
            s.is_card_present,
            s.is_fraud,
            s.fraud_pattern,
            ROW_NUMBER() OVER (PARTITION BY s.transaction_id ORDER BY s.txn_timestamp_str) AS rn
        FROM STG_TRANSACTIONS s
        INNER JOIN DIM_CARD c ON s.card_id = c.card_id
        LEFT JOIN DIM_MERCHANT m ON s.merchant_id = m.merchant_id
        WHERE s.amount > 0
    )
    SELECT
        r.*,
        TO_NUMBER(TO_CHAR(r.txn_timestamp, 'YYYYMMDD')) AS date_key,
        TO_NUMBER(TO_CHAR(r.txn_timestamp, 'HH24')) AS txn_hour,
        ROUND((CAST(r.txn_timestamp AS DATE) - DATE '1970-01-01') * 86400) AS txn_epoch_sec
    FROM ranked_stg r
    WHERE r.rn = 1
      AND r.txn_timestamp IS NOT NULL
) src
ON (tgt.transaction_id = src.transaction_id)
WHEN MATCHED THEN UPDATE SET
    tgt.amount            = src.amount,
    tgt.merchant_category = src.merchant_category,
    tgt.city              = src.city,
    tgt.country_code      = src.country_code,
    tgt.channel           = src.channel
WHEN NOT MATCHED THEN INSERT (
    transaction_id, txn_timestamp, txn_epoch_sec, date_key, txn_hour,
    card_id, customer_id, merchant_id, merchant_category,
    city, country_code, region, latitude, longitude,
    amount, currency, channel, is_card_present, is_fraud, fraud_pattern
) VALUES (
    src.transaction_id, src.txn_timestamp, src.txn_epoch_sec, src.date_key, src.txn_hour,
    src.card_id, src.customer_id, src.merchant_id, src.merchant_category,
    src.city, src.country_code, src.region, src.latitude, src.longitude,
    src.amount, src.currency, src.channel, src.is_card_present, src.is_fraud, src.fraud_pattern
);

COMMIT;
