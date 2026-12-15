# 3-Minute Demo Video Walkthrough Script

Use this script with screen recording (OBS Studio / PowerPoint / Loom / Windows Game Bar `Win+G`) to record your portfolio demo video (`demo_video.mp4`).

---

## Scene 1: Problem Statement & Architecture (0:00 – 0:35)
- **On Screen:** Show `README.md` and `docs/assets/star_schema_diagram.png`.
- **Narration:**
  > "Hi! This is Project 7: **Credit Card Transaction and Fraud Pattern Analysis** across Python, Oracle SQL, and Power BI. In banking fraud analytics, fewer than 1.2% of transactions are fraudulent, so standard accuracy is misleading. I built an end-to-end pipeline starting with 50,217 raw transactions, cleaning and auditing data quality into a 5-table Star Schema, running 5 fraud rules and statistical outlier checks, and verifying 100% parity between Python and Oracle SQL window functions."

## Scene 2: Data Quality Audit & Jupyter Notebook (0:35 – 1:15)
- **On Screen:** Open `notebooks/01_eda_cleaning_and_fraud_rules.ipynb` and `docs/03_data_quality_report.md`.
- **Narration:**
  > "First, in Python, our ETL pipeline caught and fixed 125 duplicate transaction IDs, 40 malformed `DD/MM/YYYY` timestamps, 150 inconsistent channel labels, 175 missing merchant categories and geo fields, and quarantined 67 invalid records—like orphan card IDs and negative or zero-dollar probes—leaving 50,025 clean transactions with 600 labelled frauds."

## Scene 3: Oracle SQL Window Functions & Midnight Edge Case (1:15 – 2:00)
- **On Screen:** Open `sql/oracle/03_fraud_velocity_queries.sql` and run `pytest -v` in terminal.
- **Narration:**
  > "Next, here are our Oracle SQL analytical queries. Notice how `COUNT(*) OVER (PARTITION BY card_id ORDER BY txn_timestamp RANGE BETWEEN INTERVAL '10' MINUTE PRECEDING AND CURRENT ROW)` computes rolling 10-minute velocity continuously across midnight—so a card-testing burst at `23:55` and `00:02` is still caught. Running our `pytest` suite confirms 0 mismatches across all 50,025 rows between Python and SQL."

## Scene 4: Interactive Dashboard / Power BI & Insights (2:00 – 3:00)
- **On Screen:** Open `dashboard/fraud_analytics_dashboard.html` (or Power BI Desktop with `data/powerbi/`), toggle the **Region**, **Merchant Category**, and **Risk Tier** slicers, and scroll the drill-down table.
- **Narration:**
  > "Finally, in the interactive dashboard, we can slice by region, merchant category, channel, card type, and risk tier. Overall, our 5-rule engine flags 1,030 transactions with 42.9% precision and 73.7% transaction recall—but more importantly, **92.8% dollar-weighted recall**, intercepting \$325,335 out of \$350,424 in fraud exposure. We can drill straight into any flagged transaction to inspect its 10-minute velocity count, Z-score, and triggered rules. Thanks for watching!"
