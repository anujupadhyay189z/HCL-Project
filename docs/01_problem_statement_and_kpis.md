# Problem Statement & KPI Definitions

## 1. Business Context & Problem Statement
Retail card issuers face an asymmetric trade-off in transaction fraud monitoring:
- **Severe Class Imbalance:** Only **1.20%** of transactions (**600 out of 50,025** clean transactions) are fraudulent, meaning naive accuracy metrics ("98.8% accurate by predicting zero fraud") are useless.
- **Customer Friction vs. Fraud Loss:** Flagging too aggressively generates false positives that block legitimate cardholders and drive card abandonment, whereas missed fraud leads to direct chargeback losses (**\$350,424.28** total fraud exposure across the 90-day portfolio).
- **Operational Blind Spots:** Single-transaction amount checks miss card-testing bursts, rapid duplicate swipes, cross-border impossible travel, and midnight-crossing (`23:55` → `00:02`) velocity attacks.

**Objective:** Build an auditable, end-to-end **Python + Oracle SQL + Power BI** fraud analytics pipeline that cleans raw transaction feeds, detects suspicious patterns via **5 deterministic fraud rules** and **statistical outlier metrics**, verifies **100% logic parity** between Python and Oracle SQL analytical window functions, and delivers an interactive executive and analyst alert-triage view.

---

## 2. Fraud Detection Rules Implemented

| Rule ID | Rule Name | Exact Trigger Condition | Target Fraud Typology |
| :--- | :--- | :--- | :--- |
| **R1** | `rule_velocity_burst` | `txns_in_10min >= 3` on the same `card_id` within a continuous 600-second rolling window (handles midnight crossings) | Card testing / automated bot bursts |
| **R2** | `rule_duplicate_swipe` | Same `card_id`, `merchant_id`, and `amount` within `<= 120 seconds` of the previous transaction | Double-charge / replay attacks |
| **R3** | `rule_impossible_travel` | Physical Card-Present (`is_card_present = 1` on both legs) with different `country_code` or `distance_from_prev_km > 500 km` within `<= 3600s` and `implied_speed_kmh > 800 km/h` | Cloned magstripe / compromised physical card |
| **R4** | `rule_amount_outlier` | `amount >= $500` AND (`z_score_card >= 3.0` OR `amount_to_card_median >= 5.0`) | High-ticket account takeover |
| **R5** | `rule_midnight_high_risk` | `txn_hour` between `00` and `04` AND `is_card_present = 0` (CNP) AND `amount >= $250` AND `merchant_risk_tier = 'High'` | Odd-hour e-commerce / electronics fraud |

- **Combined Flag (`is_flagged`):** `1` if `rules_triggered_count >= 1`, else `0`.
- **Composite Risk Score (`risk_score`, 0–100):** Weighted rule sum + clipped card Z-score boost; classified into `Low` (0–14), `Medium` (15–39), `High` (40–69), and `Critical` (70–100).

---

## 3. Core KPI Definitions

| KPI Name | Formula | Business Interpretation |
| :--- | :--- | :--- |
| **Labelled Fraud Rate (%)** | `Labelled Fraud Txns / Total Clean Txns * 100` | True base rate of fraud in the portfolio (`1.199%`). |
| **Flagged Alert Rate (%)** | `Flagged Txns / Total Clean Txns * 100` | Operational alert volume sent to fraud analysts (`2.059%`). |
| **Precision (%)** | `True Positives / Flagged Txns * 100` | Share of flagged alerts that are genuine fraud (measures analyst efficiency & low customer friction). |
| **Recall (%)** | `True Positives / Labelled Fraud Txns * 100` | Share of actual fraud transactions caught by the engine. |
| **F1-Score (%)** | `2 * (Precision * Recall) / (Precision + Recall)` | Harmonic balance of precision and recall under class imbalance. |
| **False Positive Rate (%)** | `False Positives / Total Legitimate Txns * 100` | Share of legitimate transactions falsely alerted (`1.190%`). |
| **Fraud Dollars Prevented (\$)** | `SUM(amount WHERE is_flagged = 1 AND is_fraud = 1)` | Direct financial exposure intercepted (`$325,335.49`). |
| **Dollar-Weighted Recall (%)** | `Fraud Dollars Prevented / Total Fraud Exposure * 100` | Share of total dollar loss intercepted (`92.84%`). |
