# Credit Card Transaction and Fraud Pattern Analysis

**Domain:** Banking & Finance | **Stack:** Python (pandas, scikit-learn, matplotlib), Oracle SQL (DDL, SQL*Loader, Analytical Window Functions, Views), Power BI / Interactive Dashboard, Pytest

![Star Schema](docs/assets/star_schema_diagram.png)

---

## Executive Summary & Key Results

This project implements an industry-grade, end-to-end credit card fraud analytics pipeline over **50,217 raw transactions** (**50,025 clean** across 750 cards, 600 customers, and 180 merchants over 90 days) with a realistic **1.199% imbalanced fraud rate** (600 labelled frauds; **\$350,424.28** total fraud exposure).

| Metric | Value | Notes |
| :--- | :---: | :--- |
| **Raw → Clean Transactions** | **50,217 → 50,025** | 125 duplicate IDs Removed; 67 invalid/orphan rows quarantined |
| **Labelled Fraud (Base Rate)** | **600 (1.199%)** | Severe class imbalance; \$350,424.28 total exposure |
| **Combined Flagged Alerts** | **1,030 (2.059%)** | True Positives: **442** \| False Positives: **588** \| False Negatives: **158** |
| **Precision / Recall / F1** | **42.91% / 73.67% / 54.23%** | False Positive Rate: **1.190%** |
| **Fraud Dollars Prevented** | **\$325,335.49 (92.84%)** | Dollar-weighted recall intercepts 92.8% of total fraud exposure |
| **Python ↔ SQL Parity** | **0 Mismatches (50,025 rows)** | Verified via SQLite 3.45+ `RANGE` & `LAG` window-function suite |

---

## Fraud Rules & Precision/Recall Breakdown

| Rule | Logic | Flagged | TP | FP | Precision | Recall | Fraud \$ Caught |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **R1: Velocity Burst** | `>= 3` txns on same card within rolling 10 min (`600s`, midnight-safe) | 92 | 91 | 1 | **98.91%** | 15.17% | \$12,269.56 |
| **R2: Duplicate Swipe** | Same `card_id + merchant_id + amount` within `<= 120s` | 45 | 45 | 0 | **100.00%** | 7.50% | \$20,128.41 |
| **R3: Impossible Travel** | Physical Card-Present geo hop `> 500 km` or diff country within `60 min` & `> 800 km/h` | 224 | 54 | 170 | 24.11% | 9.00% | \$58,346.73 |
| **R4: High-Value Outlier** | `amount >= $500` AND (`z_score_card >= 3.0` OR `>= 5x card median`) | 657 | 279 | 378 | 42.47% | **46.50%** | **\$284,595.60** |
| **R5: Midnight High-Risk CNP** | `00:00–04:59` + CNP + `amount >= $250` + High-Risk MCC | 162 | 122 | 40 | **75.31%** | 20.33% | \$87,262.80 |
| **Combined Rule Engine** | `rules_triggered_count >= 1` | **1,030** | **442** | **588** | **42.91%** | **73.67%** | **\$325,335.49** |

![Rule Performance](docs/assets/rule_precision_recall.png)

---

## Repository Structure

```text
├── data/
│   ├── raw/                   # Raw 50,217-row dataset with seeded DQ defects
│   ├── processed/             # Cleaned Star Schema CSVs + dq_quarantine.csv + evaluation summary
│   └── powerbi/               # Power BI import-ready Star Schema tables
├── docs/
│   ├── 01_problem_statement_and_kpis.md
│   ├── 02_data_model_star_schema.md
│   ├── 03_data_quality_report.md
│   ├── 04_executive_insights_summary.md
│   ├── 05_demo_video_script.md
│   └── assets/                # Star Schema PNG & EDA/Evaluation charts
├── notebooks/
│   └── 01_eda_cleaning_and_fraud_rules.ipynb
├── sql/
│   ├── oracle/                # 01_ddl_star_schema.sql, 02_load_and_ctl.sql, 03_fraud_velocity_queries.sql, 04_views_powerbi.sql
│   └── sqlite_verify/         # Executable SQLite verification queries
├── src/
│   ├── generate_dataset.py
│   ├── etl_clean_and_score.py
│   ├── sql_verifier.py
│   ├── load_to_oracle.py
│   └── build_diagrams_and_dashboard.py
├── dashboard/
│   └── fraud_analytics_dashboard.html   # Interactive HTML dashboard (slicers + drill-down)
├── powerbi/
│   ├── dax_measures.dax
│   ├── powerbi_theme.json
│   └── POWERBI_BUILD_GUIDE.md
└── tests/
    └── test_fraud_pipeline.py
```

---

## Quickstart & Reproducibility

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Generate raw dataset (50,217 rows, deterministic seed=42)
python src/generate_dataset.py

# 3. Run ETL cleaning, DQ quarantine, 5 fraud rules, ML benchmark & Star Schema export
python src/etl_clean_and_score.py

# 4. Verify 100% Python <-> SQL window-function parity
python src/sql_verifier.py

# 5. Regenerate diagrams, charts & interactive HTML dashboard
python src/build_diagrams_and_dashboard.py

# 6. Run automated test suite (imbalance, duplicates, midnight crossings, SQL parity)
pytest -v
```

### Viewing the Dashboards
- **Instant Interactive Browser Dashboard:** Open [`dashboard/fraud_analytics_dashboard.html`](dashboard/fraud_analytics_dashboard.html) in any browser — includes live slicers (Region, Merchant Category, Channel, Card Type, Risk Tier), KPI cards, hourly midnight pattern chart, rule evaluation table, and searchable 300-row alert drill-down.
- **Power BI Desktop (`.pbix`):** Follow [`powerbi/POWERBI_BUILD_GUIDE.md`](powerbi/POWERBI_BUILD_GUIDE.md) using the Star Schema tables in `data/powerbi/`, [`powerbi/dax_measures.dax`](powerbi/dax_measures.dax), and [`powerbi/powerbi_theme.json`](powerbi/powerbi_theme.json).
- **Oracle Database:** Run `sql/oracle/01_ddl_star_schema.sql`, load via `sql/oracle/fact_transactions.ctl` or `src/load_to_oracle.py`, then execute `sql/oracle/03_fraud_velocity_queries.sql` and `sql/oracle/04_views_powerbi.sql`.
