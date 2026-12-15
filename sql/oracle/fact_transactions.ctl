-- SQL*Loader Control File for loading cleaned FACT_TRANSACTIONS into Oracle
OPTIONS (SKIP=1, ERRORS=50, DIRECT=TRUE)
LOAD DATA
INFILE '../../data/processed/fact_transactions.csv'
BADFILE 'fact_transactions.bad'
DISCARDFILE 'fact_transactions.dsc'
TRUNCATE INTO TABLE FACT_TRANSACTIONS
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    transaction_id,
    txn_timestamp TIMESTAMP "YYYY-MM-DD HH24:MI:SS",
    card_id,
    customer_id,
    merchant_id,
    merchant_category,
    city,
    country_code,
    region,
    latitude,
    longitude,
    amount,
    currency,
    channel,
    is_card_present,
    is_fraud,
    fraud_pattern,
    merchant_risk_tier FILLER,
    txn_epoch_sec,
    txn_hour,
    date_key,
    txns_in_10min,
    spend_in_10min,
    seconds_since_prev_txn,
    distance_from_prev_km,
    implied_speed_kmh,
    card_avg_amt FILLER,
    card_std_amt FILLER,
    card_median_amt FILLER,
    z_score_card,
    amount_to_card_median,
    mcc_iqr_upper FILLER,
    is_iqr_outlier,
    rule_velocity_burst,
    rule_duplicate_swipe,
    rule_impossible_travel,
    rule_amount_outlier,
    rule_midnight_high_risk,
    rules_triggered_count,
    is_flagged,
    risk_score,
    risk_tier,
    triggered_rules_label
)
