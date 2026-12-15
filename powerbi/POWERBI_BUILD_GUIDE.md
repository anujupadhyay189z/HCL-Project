# Power BI Dashboard Build & `.pbix` Save Guide

Power BI Desktop (`PBIDesktop.exe`) is installed on your machine. Follow these steps to build, customize, and save your `.pbix` file in under 5 minutes using the pre-cleaned Star Schema CSVs in `data/powerbi/` (or directly from Oracle views in `sql/oracle/04_views_powerbi.sql`).

## 1. Load the Star Schema Data
1. Open **Power BI Desktop**.
2. Go to **Home → Get Data → Text/CSV** (or **Oracle Database** if connected to Oracle) and load all 5 files from `data/powerbi/`:
   - `fact_transactions.csv`
   - `dim_customer.csv`
   - `dim_card.csv`
   - `dim_merchant.csv`
   - `dim_date.csv`
   - *(Optional summary table)* `fraud_evaluation_summary.csv`
3. Verify **Model View** relationships (Many-to-One, Single direction):
   - `fact_transactions[date_key]` → `dim_date[date_key]`
   - `fact_transactions[card_id]` → `dim_card[card_id]`
   - `fact_transactions[customer_id]` → `dim_customer[customer_id]`
   - `fact_transactions[merchant_id]` → `dim_merchant[merchant_id]`
   - *(Deactivate or omit direct `dim_card[customer_id]` → `dim_customer[customer_id]` if Power BI detects ambiguity with `fact_transactions`.)*

## 2. Apply Executive Theme & DAX Measures
1. Go to **View → Themes → Browse for themes** and select `powerbi/powerbi_theme.json`.
2. Create a dedicated `_Measures` table (**Home → Enter Data**) and paste the measures from `powerbi/dax_measures.dax`:
   - `Total Transactions`, `Total Spend USD`, `Labelled Fraud Txns`, `Flagged Transactions`, `Fraud Precision %`, `Fraud Recall %`, `Fraud F1 Score %`, `Fraud Dollars Prevented`, `Dollar-Weighted Recall %`.
3. Format percentage measures as `0.00%` and USD measures as `$#,##0.00`.

## 3. Recommended 3-Page Layout (With Slicers & Drill-Down)

### Page 1: Executive Fraud Overview
- **Top Slicers (5)**: `dim_date[month_name]`, `dim_merchant[region]`, `dim_merchant[merchant_category]`, `dim_card[card_type]`, `fact_transactions[channel]`.
- **KPI Cards (6)**: `Total Transactions`, `Labelled Fraud Txns` (600), `Flagged Transactions` (1,030), `Fraud Precision %` (42.91%), `Fraud Recall %` (73.67%), `Fraud Dollars Prevented` ($325,335).
- **Visuals**:
  - *Line & Clustered Column Chart*: Daily `Flagged Transactions` vs `Labelled Fraud Txns` (`dim_date[full_date]`) with drill-down hierarchy (`month_name` → `full_date`).
  - *Bar Chart*: `Labelled Fraud Exposure USD` vs `Fraud Dollars Prevented` by `dim_merchant[merchant_category]`.
  - *Donut Chart*: `Flagged Transactions` by `fact_transactions[risk_tier]`.

### Page 2: Fraud Rules & Velocity Deep Dive
- **Table / Matrix**: `fraud_evaluation_summary` showing Precision %, Recall %, F1 %, True Positives, False Positives, and Fraud $ Caught across R1–R5.
- **Line Chart**: Hourly Fraud Rate % (`fact_transactions[txn_hour]` 0–23) highlighting the `00:00–04:59` midnight risk spike.
- **Scatter Plot**: `txns_in_10min` (X) vs `amount` (Y), colored by `is_fraud`, sized by `risk_score`.

### Page 3: Flagged Transaction Audit Queue (Drill-Through Target)
- **Slicers**: `risk_tier`, `triggered_rules_label`, `country_code`.
- **Detail Table** (matching `VW_PBI_FLAGGED_TRANSACTIONS`):
  - `transaction_id`, `txn_timestamp`, `card_id`, `merchant_name`, `merchant_category`, `city`, `country_code`, `amount`, `txns_in_10min`, `z_score_card`, `risk_score`, `risk_tier`, `triggered_rules_label`, `is_flagged`, `is_fraud`.
  - Add conditional formatting data bars on `risk_score` and red/green icon rules on `is_fraud`.
- **Save As**: `powerbi/CreditCardFraudAnalysis.pbix`.
