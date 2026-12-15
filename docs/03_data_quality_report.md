# Data Quality Audit Report

**Source File:** `data/raw/credit_card_transactions_raw.csv`  
**ETL Pipeline:** `src/etl_clean_and_score.py`  
**Audit Output:** `data/processed/dq_quarantine.csv` & `reports/pipeline_metrics.json`

---

## 1. Executive Reconciliation Summary

| Pipeline Stage | Row Count | Notes |
| :--- | ---: | :--- |
| **Raw Landing Transactions** | **50,217** | Includes seeded ETL replay duplicates, nulls, format drift, and invalid records |
| Exact `transaction_id` Duplicates Removed | -125 | Retained first occurrence after deterministic timestamp parsing |
| Quarantined Invalid Rows (`dq_quarantine.csv`) | -67 | Orphan `card_id`s (`12`), negative amounts (`41`), zero-dollar probes (`15`), 1 overlap |
| **Clean Valid Transactions (`FACT_TRANSACTIONS`)** | **50,025** | 100% referential integrity across all 4 dimension tables; 0 nulls in required keys |
| **Labelled Fraud Count (Clean)** | **600** | 1.199% fraud rate (3 fraud rows were dropped as exact `transaction_id` replay duplicates) |

---

## 2. Detailed Data-Quality Checks & Remediations

| Check ID | Defect Category | Records Detected | Remediation Applied | Post-Clean Status |
| :--- | :--- | ---: | :--- | :--- |
| **DQ-01** | Exact Duplicate `transaction_id` | 125 | Deduplicated on `transaction_id` (`keep='first'`) | **0 duplicates** (`transaction_id` unique) |
| **DQ-02** | Malformed Timestamp Strings (`DD/MM/YYYY` + whitespace) | 40 | Trimmed whitespace & parsed mixed formats into ISO-8601 `YYYY-MM-DD HH:MM:SS` | **0 unparseable** timestamps |
| **DQ-03** | Channel Casing & Whitespace Drift (`" online "`, `"POS CHIP  "`) | 150 | Normalized to canonical values (`Online`, `POS Chip`, `Contactless`, `Mobile App`) | **100% canonical** |
| **DQ-04** | Missing `merchant_category` | 85 | Imputed via `merchant_id` lookup against `DIM_MERCHANT` | **0 nulls** |
| **DQ-05** | Missing `city` | 60 | Imputed via `merchant_id` lookup against `DIM_MERCHANT` | **0 nulls** |
| **DQ-06** | Missing `country_code` | 30 | Imputed via `merchant_id` lookup against `DIM_MERCHANT` | **0 nulls** |
| **DQ-07** | Orphan `card_id` (`CARD-99xx` not in `DIM_CARD`) | 12 | Quarantined to `dq_quarantine.csv` (`ORPHAN_CARD_ID`) | **0 FK violations** |
| **DQ-08** | Negative Transaction Amounts | 41 | Quarantined (`NEGATIVE_AMOUNT`) to enforce `CHK_FACT_AMT (amount > 0)` | **0 negative amounts** |
| **DQ-09** | Zero-Dollar Amounts (`$0.00` probes) | 15 | Quarantined (`ZERO_AMOUNT`) | **0 zero amounts** |

---

## 3. Cross-Tool Reconciliation (Python vs. SQLite/Oracle Window Logic)

Executed via `src/sql_verifier.py` against all **50,025** cleaned rows:
- **10-Minute Rolling Velocity Count (`txns_in_10min`) Mismatches:** `0`
- **R1 (`rule_velocity_burst`) Mismatches:** `0`
- **R2 (`rule_duplicate_swipe`) Mismatches:** `0`
- **R5 (`rule_midnight_high_risk`) Mismatches:** `0`
- **Midnight Crossing Bursts (`23:xx` → `00:xx`):** `8` transactions verified across date boundaries without window reset.
- **Flagged vs. Labelled Counts:** `1,030` Flagged / `600` Labelled Fraud (`TP=442`, `FP=588`, `FN=158`, Precision=`42.91%`, Recall=`73.67%`).
