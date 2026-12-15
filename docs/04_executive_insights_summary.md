# Executive Insights Summary

**Portfolio Scope:** 50,025 cleaned credit card transactions totaling **\$6,271,711.64** across 750 cards and 180 merchants (90-day period).

---

## 1. Headline Findings & Precision/Recall Performance

- **Severe Class Imbalance:** Only **600 of 50,025** transactions (**1.199%**) are fraudulent, representing **\$350,424.28** in direct fraud exposure (5.59% of total dollar volume because fraud tickets average **\$584.04** vs. **\$119.80** for legitimate spend).
- **Combined 5-Rule Engine Performance:**
  - **Flagged Transactions:** **1,030** (2.06% alert rate)
  - **True Positives (Caught Fraud):** **442** | **False Positives:** **588** (1.19% FPR) | **False Negatives:** **158**
  - **Transaction-Count Precision:** **42.91%** | **Recall:** **73.67%** | **F1-Score:** **54.23%**
  - **Dollar-Weighted Recall (Financial Impact):** **92.84%** (**\$325,335.49** of \$350,424.28 fraud exposure intercepted!).

![Rule Precision Recall](assets/rule_precision_recall.png)

---

## 2. Rule-by-Rule Effectiveness & Tradeoffs

| Rule | Flagged | TP | FP | Precision | Recall | Fraud \$ Prevented | Key Takeaway |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| **R1: Velocity Burst (>=3 txns / 10m)** | 92 | 91 | 1 | **98.91%** | 15.17% | \$12,269.56 | Highest signal-to-noise ratio; catches card-testing bots including midnight rollovers (`23:55 -> 00:02`), though the first 2 probe swipes precede the 3rd-txn trigger. |
| **R2: Duplicate Swipe (<=120s same amt)** | 45 | 45 | 0 | **100.00%** | 7.50% | \$20,128.41 | Zero false positives; ideal for instant automated decline/OTP challenge on repeat identical charges. |
| **R3: Impossible Travel (>800 km/h)** | 224 | 54 | 170 | 24.11% | 9.00% | \$58,346.73 | Catches 54/55 cloned physical card hops, but domestic multi-city authorized users / shared family cards create 170 false alerts. |
| **R4: High-Value Outlier (Z>=3 or 5x med)** | 657 | 279 | 378 | 42.47% | **46.50%** | **\$284,595.60** | Drives **87.5%** of total dollars saved; generates 378 legitimate high-ticket alerts suitable for step-up SMS/3DS rather than hard declines. |
| **R5: Midnight High-Risk CNP (00–04h)** | 162 | 122 | 40 | **75.31%** | 20.33% | \$87,262.80 | Strong precision in odd-hour e-commerce (`00:00–04:59`), where fraud rates spike above 13–17% vs. ~0.7% daytime baseline. |

---

## 3. Fraud Pattern & Behavioral Insights

![Fraud Patterns EDA](assets/fraud_patterns_eda.png)

1. **Midnight Anomaly (`00:00–04:59`):** While overall transaction volume drops sharply after midnight, the **fraud rate jumps >10x** (13%–17% hourly fraud rate between `00:00` and `02:59` vs. <1% during `09:00–18:00`). Continuous epoch-based SQL `RANGE BETWEEN INTERVAL '10' MINUTE PRECEDING` captured **8 cross-midnight velocity bursts** that naive `GROUP BY date_key` windows would have missed.
2. **High-Risk Merchant Categories:** `Online Retail` (~3.0% fraud rate), `Electronics & Gadgets` (~2.1%), `Luxury & Jewelry` (~2.0%), `Digital Goods & Gaming` (~2.0%), and `Travel & Airlines` (~1.7%) account for the vast majority of fraud losses compared to `Department Stores` and `Grocery & Supermarkets` (<0.45%).
3. **Why 158 Labelled Frauds Were Missed (`False Negatives`):**
   - **90** were the initial 1st/2nd transactions of `Velocity_Burst` sequences before the 3rd swipe triggered `R1`.
   - **23** were the initial swipes of `Duplicate_Swipe` pairs before the repeat swipe triggered `R2`.
   - **45** were `Low_Profile_CNP` transactions (\$45–\$180 daytime online purchases) designed to stay below static amount/velocity thresholds.

---

## 4. Rule Engine vs. Machine Learning Benchmark (30% Holdout Test Set)

| Approach | Precision | Recall | F1-Score | Notes |
| :--- | ---: | ---: | ---: | :--- |
| **Combined 5-Rule Engine** | 39.18% | 73.96% | 51.23% | Transparent, auditable, zero-latency SQL/real-time deployment |
| **Logistic Regression (`class_weight='balanced'`)** | 14.90% | **92.31%** | 25.66% | ROC-AUC **0.9837**, PR-AUC **0.7393**; catches `Low_Profile_CNP` but increases false alerts |
| **Isolation Forest (Unsupervised)** | **62.50%** | 71.01% | **66.48%** | Best F1 balance by combining velocity, geo-speed, and Z-score jointly |

---

## 5. Actionable Recommendations for Risk Operations

1. **Tiered Action Policy (Reduce Customer Friction):** Auto-decline or freeze **R1 (98.9% prec)** and **R2 (100% prec)** alerts; route **R4 (High-Value Outlier)** and **R3 (Domestic Impossible Travel)** to **3D-Secure / SMS One-Time Passcode step-up** instead of hard declines to eliminate customer friction on the 548 legitimate high-value/travel alerts.
2. **Enforce Cross-Border Geo-Lock on R3:** Restricting `R3` hard alerts to **international country hops (`country_code != prev_country`)** while using soft step-up for domestic city hops will cut false positives by >60% while retaining nearly 100% of international cloned-card detection.
3. **Deploy Hybrid Rule + Isolation Forest Scoring:** Pair the deterministic Oracle SQL rules with the Isolation Forest anomaly score for `Low_Profile_CNP` detection during daytime hours.
