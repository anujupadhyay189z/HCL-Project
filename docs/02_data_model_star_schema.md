# Data Model & Star Schema Architecture

The analytics warehouse uses a **Star Schema** (`FACT_TRANSACTIONS` surrounded by 4 conformed dimensions: `DIM_CUSTOMER`, `DIM_CARD`, `DIM_MERCHANT`, `DIM_DATE`), implemented identically in Oracle SQL (`sql/oracle/01_ddl_star_schema.sql`), Power BI (`data/powerbi/`), and SQLite verification (`src/sql_verifier.py`).

## Visual Star Schema Diagram

![Star Schema Diagram](assets/star_schema_diagram.png)

## Entity-Relationship Diagram (Mermaid)

```mermaid
erDiagram
    DIM_CUSTOMER ||--o{ DIM_CARD : "owns (1:N)"
    DIM_CUSTOMER ||--o{ FACT_TRANSACTIONS : "initiates (1:N)"
    DIM_CARD     ||--o{ FACT_TRANSACTIONS : "used_in (1:N)"
    DIM_MERCHANT ||--o{ FACT_TRANSACTIONS : "processes (1:N)"
    DIM_DATE     ||--o{ FACT_TRANSACTIONS : "occurred_on (1:N)"

    DIM_CUSTOMER {
        varchar2 customer_id PK
        varchar2 customer_segment
        number age
        number credit_score
        varchar2 income_band
        varchar2 home_city
        char home_country
        varchar2 home_region
    }

    DIM_CARD {
        varchar2 card_id PK
        varchar2 customer_id FK
        varchar2 card_network
        varchar2 card_type
        number credit_limit
        number baseline_ticket
        number issue_year
    }

    DIM_MERCHANT {
        varchar2 merchant_id PK
        varchar2 merchant_name
        varchar2 merchant_category
        varchar2 mcc_code
        varchar2 merchant_risk_tier
        varchar2 city
        char country_code
        varchar2 region
    }

    DIM_DATE {
        number date_key PK
        date full_date
        number year
        varchar2 quarter
        number month_num
        varchar2 month_name
        varchar2 day_name
        number is_weekend
    }

    FACT_TRANSACTIONS {
        varchar2 transaction_id PK
        timestamp txn_timestamp
        number txn_epoch_sec
        number date_key FK
        varchar2 card_id FK
        varchar2 customer_id FK
        varchar2 merchant_id FK
        number amount
        varchar2 channel
        number is_card_present
        number txns_in_10min
        number spend_in_10min
        number seconds_since_prev_txn
        number distance_from_prev_km
        number z_score_card
        number rule_velocity_burst
        number rule_duplicate_swipe
        number rule_impossible_travel
        number rule_amount_outlier
        number rule_midnight_high_risk
        number is_flagged
        number risk_score
        varchar2 risk_tier
        number is_fraud
    }
```

## Table Inventory & Grain

| Table | Type | Grain | Row Count | Primary Key |
| :--- | :--- | :--- | ---: | :--- |
| `FACT_TRANSACTIONS` | Fact | 1 row per cleaned valid transaction | 50,025 | `transaction_id` |
| `DIM_CUSTOMER` | Dimension | 1 row per cardholder | 600 | `customer_id` |
| `DIM_CARD` | Dimension | 1 row per issued credit card | 750 | `card_id` |
| `DIM_MERCHANT` | Dimension | 1 row per merchant terminal/MID | 180 | `merchant_id` |
| `DIM_DATE` | Dimension | 1 row per calendar day (`2026-07-01` – `2026-09-29`) | 91 | `date_key` |
| `DQ_QUARANTINE` | Audit | Rejected raw rows (orphan cards, amount <= 0) | 67 | `quarantine_id` |
