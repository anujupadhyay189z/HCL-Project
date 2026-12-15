-- =============================================================================
-- Project 7: Credit Card Transaction and Fraud Pattern Analysis
-- File: 01_ddl_star_schema.sql
-- Target RDBMS: Oracle Database 19c / 21c / 23ai
-- Purpose: Star Schema DDL (Dimensions, Fact, Constraints, Indexes, DQ Audit)
-- =============================================================================

-- Clean teardown (optional for re-runs)
BEGIN
    FOR t IN (
        SELECT table_name FROM user_tables
        WHERE table_name IN (
            'FACT_TRANSACTIONS', 'DQ_QUARANTINE', 'DQ_AUDIT_LOG',
            'STG_TRANSACTIONS', 'DIM_DATE', 'DIM_MERCHANT',
            'DIM_CARD', 'DIM_CUSTOMER'
        )
    ) LOOP
        EXECUTE IMMEDIATE 'DROP TABLE ' || t.table_name || ' CASCADE CONSTRAINTS PURGE';
    END LOOP;
END;
/

-- -----------------------------------------------------------------------------
-- 1. Dimension: Customer
-- -----------------------------------------------------------------------------
CREATE TABLE DIM_CUSTOMER (
    customer_id       VARCHAR2(20)   NOT NULL,
    customer_segment  VARCHAR2(20)   NOT NULL,
    age               NUMBER(3)      NOT NULL,
    credit_score      NUMBER(3)      NOT NULL,
    income_band       VARCHAR2(25)   NOT NULL,
    home_city         VARCHAR2(60)   NOT NULL,
    home_country      CHAR(2)        NOT NULL,
    home_region       VARCHAR2(20)   NOT NULL,
    home_lat          NUMBER(9,4),
    home_lon          NUMBER(9,4),
    created_at        TIMESTAMP      DEFAULT SYSTIMESTAMP NOT NULL,
    CONSTRAINT PK_DIM_CUSTOMER PRIMARY KEY (customer_id),
    CONSTRAINT CHK_CUST_AGE CHECK (age BETWEEN 18 AND 120),
    CONSTRAINT CHK_CUST_SCORE CHECK (credit_score BETWEEN 300 AND 850)
);

-- -----------------------------------------------------------------------------
-- 2. Dimension: Card
-- -----------------------------------------------------------------------------
CREATE TABLE DIM_CARD (
    card_id           VARCHAR2(20)   NOT NULL,
    customer_id       VARCHAR2(20)   NOT NULL,
    card_network      VARCHAR2(20)   NOT NULL,
    card_type         VARCHAR2(20)   NOT NULL,
    credit_limit      NUMBER(12,2)   NOT NULL,
    baseline_ticket   NUMBER(10,2),
    issue_year        NUMBER(4)      NOT NULL,
    is_active         NUMBER(1)      DEFAULT 1 NOT NULL,
    CONSTRAINT PK_DIM_CARD PRIMARY KEY (card_id),
    CONSTRAINT FK_CARD_CUSTOMER FOREIGN KEY (customer_id) REFERENCES DIM_CUSTOMER(customer_id),
    CONSTRAINT CHK_CARD_LIMIT CHECK (credit_limit > 0),
    CONSTRAINT CHK_CARD_ACTIVE CHECK (is_active IN (0, 1))
);

-- -----------------------------------------------------------------------------
-- 3. Dimension: Merchant
-- -----------------------------------------------------------------------------
CREATE TABLE DIM_MERCHANT (
    merchant_id         VARCHAR2(20)  NOT NULL,
    merchant_name       VARCHAR2(120) NOT NULL,
    merchant_category   VARCHAR2(60)  NOT NULL,
    mcc_code            VARCHAR2(10)  NOT NULL,
    merchant_risk_tier  VARCHAR2(15)  NOT NULL,
    typical_ticket      NUMBER(10,2),
    ticket_sigma        NUMBER(6,2),
    city                VARCHAR2(60)  NOT NULL,
    country_code        CHAR(2)       NOT NULL,
    region              VARCHAR2(20)  NOT NULL,
    latitude            NUMBER(9,4),
    longitude           NUMBER(9,4),
    CONSTRAINT PK_DIM_MERCHANT PRIMARY KEY (merchant_id),
    CONSTRAINT CHK_MERCH_RISK CHECK (merchant_risk_tier IN ('Low', 'Medium', 'High'))
);

-- -----------------------------------------------------------------------------
-- 4. Dimension: Date
-- -----------------------------------------------------------------------------
CREATE TABLE DIM_DATE (
    date_key          NUMBER(8)      NOT NULL,
    full_date         DATE           NOT NULL,
    year              NUMBER(4)      NOT NULL,
    quarter           VARCHAR2(4)    NOT NULL,
    month_num         NUMBER(2)      NOT NULL,
    month_name        VARCHAR2(15)   NOT NULL,
    day_of_month      NUMBER(2)      NOT NULL,
    day_of_week_num   NUMBER(1)      NOT NULL,
    day_name          VARCHAR2(12)   NOT NULL,
    is_weekend        NUMBER(1)      NOT NULL,
    CONSTRAINT PK_DIM_DATE PRIMARY KEY (date_key),
    CONSTRAINT CHK_DATE_WEEKEND CHECK (is_weekend IN (0, 1))
);

-- -----------------------------------------------------------------------------
-- 5. Fact: Credit Card Transactions (Cleaned + Enriched + Rule Flags)
-- -----------------------------------------------------------------------------
CREATE TABLE FACT_TRANSACTIONS (
    transaction_id          VARCHAR2(30)   NOT NULL,
    txn_timestamp           TIMESTAMP(0)   NOT NULL,
    txn_epoch_sec           NUMBER(14)     NOT NULL,
    date_key                NUMBER(8)      NOT NULL,
    txn_hour                NUMBER(2)      NOT NULL,
    card_id                 VARCHAR2(20)   NOT NULL,
    customer_id             VARCHAR2(20)   NOT NULL,
    merchant_id             VARCHAR2(20)   NOT NULL,
    merchant_category       VARCHAR2(60)   NOT NULL,
    city                    VARCHAR2(60)   NOT NULL,
    country_code            CHAR(2)        NOT NULL,
    region                  VARCHAR2(20)   NOT NULL,
    latitude                NUMBER(9,4),
    longitude               NUMBER(9,4),
    amount                  NUMBER(12,2)   NOT NULL,
    currency                CHAR(3)        DEFAULT 'USD' NOT NULL,
    channel                 VARCHAR2(25)   NOT NULL,
    is_card_present         NUMBER(1)      NOT NULL,
    -- Velocity & statistical features
    txns_in_10min           NUMBER(5)      DEFAULT 1,
    spend_in_10min          NUMBER(12,2),
    seconds_since_prev_txn  NUMBER(12),
    distance_from_prev_km   NUMBER(10,2),
    implied_speed_kmh       NUMBER(10,1),
    z_score_card            NUMBER(8,3),
    amount_to_card_median   NUMBER(8,2),
    is_iqr_outlier          NUMBER(1)      DEFAULT 0,
    -- Fraud Rule Flags & Labels
    rule_velocity_burst     NUMBER(1)      DEFAULT 0 NOT NULL,
    rule_duplicate_swipe    NUMBER(1)      DEFAULT 0 NOT NULL,
    rule_impossible_travel  NUMBER(1)      DEFAULT 0 NOT NULL,
    rule_amount_outlier     NUMBER(1)      DEFAULT 0 NOT NULL,
    rule_midnight_high_risk NUMBER(1)      DEFAULT 0 NOT NULL,
    rules_triggered_count   NUMBER(2)      DEFAULT 0 NOT NULL,
    is_flagged              NUMBER(1)      DEFAULT 0 NOT NULL,
    risk_score              NUMBER(5,1)    DEFAULT 0 NOT NULL,
    risk_tier               VARCHAR2(15)   DEFAULT 'Low' NOT NULL,
    triggered_rules_label   VARCHAR2(200),
    is_fraud                NUMBER(1)      NOT NULL,
    fraud_pattern           VARCHAR2(40),
    CONSTRAINT PK_FACT_TXN PRIMARY KEY (transaction_id),
    CONSTRAINT FK_FACT_DATE FOREIGN KEY (date_key) REFERENCES DIM_DATE(date_key),
    CONSTRAINT FK_FACT_CARD FOREIGN KEY (card_id) REFERENCES DIM_CARD(card_id),
    CONSTRAINT FK_FACT_CUST FOREIGN KEY (customer_id) REFERENCES DIM_CUSTOMER(customer_id),
    CONSTRAINT FK_FACT_MERCH FOREIGN KEY (merchant_id) REFERENCES DIM_MERCHANT(merchant_id),
    CONSTRAINT CHK_FACT_AMT CHECK (amount > 0),
    CONSTRAINT CHK_FACT_FRAUD CHECK (is_fraud IN (0, 1)),
    CONSTRAINT CHK_FACT_FLAGGED CHECK (is_flagged IN (0, 1))
);

-- Critical performance indexes for Oracle window velocity checks & Power BI slicers
CREATE INDEX IDX_FACT_CARD_TS ON FACT_TRANSACTIONS (card_id, txn_timestamp);
CREATE INDEX IDX_FACT_DATE_KEY ON FACT_TRANSACTIONS (date_key);
CREATE INDEX IDX_FACT_MERCHANT ON FACT_TRANSACTIONS (merchant_id);
CREATE INDEX IDX_FACT_FLAGGED_FRAUD ON FACT_TRANSACTIONS (is_flagged, is_fraud);

-- -----------------------------------------------------------------------------
-- 6. Staging & Data Quality Audit Tables
-- -----------------------------------------------------------------------------
CREATE TABLE STG_TRANSACTIONS (
    transaction_id          VARCHAR2(30),
    txn_timestamp_str       VARCHAR2(30),
    card_id                 VARCHAR2(20),
    customer_id             VARCHAR2(20),
    merchant_id             VARCHAR2(20),
    merchant_category       VARCHAR2(60),
    city                    VARCHAR2(60),
    country_code            VARCHAR2(10),
    region                  VARCHAR2(20),
    latitude                NUMBER(9,4),
    longitude               NUMBER(9,4),
    amount                  NUMBER(12,2),
    currency                VARCHAR2(10),
    channel                 VARCHAR2(40),
    is_card_present         NUMBER(1),
    is_fraud                NUMBER(1),
    fraud_pattern           VARCHAR2(40)
);

CREATE TABLE DQ_QUARANTINE (
    quarantine_id      NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    transaction_id     VARCHAR2(30),
    card_id            VARCHAR2(20),
    amount             NUMBER(12,2),
    txn_timestamp_str  VARCHAR2(30),
    quarantine_reason  VARCHAR2(50) NOT NULL,
    logged_at          TIMESTAMP DEFAULT SYSTIMESTAMP NOT NULL
);

CREATE TABLE DQ_AUDIT_LOG (
    audit_id           NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_timestamp      TIMESTAMP DEFAULT SYSTIMESTAMP NOT NULL,
    check_name         VARCHAR2(80) NOT NULL,
    records_affected   NUMBER(12) NOT NULL,
    remediation_action VARCHAR2(150) NOT NULL
);
