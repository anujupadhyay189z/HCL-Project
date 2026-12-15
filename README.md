# 💳 Credit Card Transaction & Fraud Pattern Analysis

<p align="center">

**An End-to-End Banking Fraud Analytics & Detection System**

*Data Engineering • Fraud Analytics • SQL • Machine Learning • Business Intelligence*

</p>

<p align="center">

![Python](https://img.shields.io/badge/Python-3.x-blue?logo=python)
![Pandas](https://img.shields.io/badge/Pandas-Data_Processing-150458?logo=pandas)
![Scikit Learn](https://img.shields.io/badge/Scikit--Learn-ML-orange?logo=scikitlearn)
![Oracle SQL](https://img.shields.io/badge/Oracle-SQL-red?logo=oracle)
![Power BI](https://img.shields.io/badge/Power_BI-Dashboard-yellow?logo=powerbi)
![Pytest](https://img.shields.io/badge/Pytest-Testing-green?logo=pytest)
![Status](https://img.shields.io/badge/Project-Completed-success)

</p>

---

## 📌 1. Project Overview

Credit card fraud is one of the major challenges faced by modern banking and financial institutions. Detecting suspicious transactions accurately while minimizing false alarms is essential for protecting customers and reducing financial losses.

This project develops an **end-to-end Credit Card Fraud Analytics and Detection Pipeline** that processes transaction data, identifies suspicious behavioral patterns, evaluates fraud detection performance, and presents actionable insights through interactive dashboards.

The system combines:

- Python-based data cleaning and fraud analytics.
- Rule-based fraud detection using five behavioral rules.
- Machine Learning benchmarking.
- Oracle SQL database design and analytical queries.
- Star Schema data modeling.
- Power BI-ready analytical datasets.
- Interactive HTML dashboard.
- Automated testing and SQL verification.

**The objective:** Transform raw banking transaction data into reliable fraud intelligence and measurable business insights.

## 📊 2. Executive Summary & Key Results

The pipeline processes **50,217 raw credit card transactions** and produces 50,025 clean transactions across 750 cards, 600 customers, and 180 merchants over a 90-day observation period.

### Key Performance Indicators

| Performance Metric | Result |
|---|---:|
| Raw Transactions | 50,217 |
| Clean Transactions | 50,025 |
| Duplicate Transaction IDs Removed | 125 |
| Invalid / Orphan Records Quarantined | 67 |
| Total Credit Cards | 750 |
| Total Customers | 600 |
| Total Merchants | 180 |
| Observation Period | 90 Days |
| Labelled Fraud Transactions | 600 |
| Fraud Base Rate | 1.199% |
| Total Fraud Exposure | $350,424.28 |
| Combined Flagged Transactions | 1,030 |
| True Positives (TP) | 442 |
| False Positives (FP) | 588 |
| False Negatives (FN) | 158 |

### Fraud Detection Performance

| Evaluation Metric | Result |
|---|---:|
| Precision | **42.91%** |
| Recall | **73.67%** |
| F1-Score | **54.23%** |
| False Positive Rate | **1.190%** |
| Dollar-Weighted Fraud Recall | **92.84%** |
| Fraud Exposure Intercepted | **$325,335.49** |

**Key Business Insight:** Although the rule engine detects 73.67% of fraudulent transactions, it captures 92.84% of the total fraudulent transaction value. This highlights the importance of evaluating fraud detection using both transaction-level and financial-impact metrics.

---

## 🏗️ 3. System Architecture

The project follows a modular end-to-end data analytics architecture.

```mermaid
flowchart TD
    A["Raw Transaction Dataset"] --> B["Data Quality & ETL Pipeline"]
    B --> C["Duplicate Removal"]
    B --> D["Invalid Record Quarantine"]
    C --> E["Clean Transaction Dataset"]
    D --> E
    E --> F["Feature Engineering"]
    F --> G["Five Rule-Based Fraud Detectors"]
    F --> H["Machine Learning Benchmark"]
    G --> I["Fraud Scoring & Evaluation"]
    H --> I
    I --> J["Star Schema Data Model"]
    J --> K["Oracle SQL Database"]
    J --> L["Power BI Dataset"]
    I --> M["Interactive HTML Dashboard"]
    K --> N["SQL Analytics & Views"]
    N --> L
    L --> O["Business Intelligence"]
    M --> O
```

### Processing Workflow

1. **Data Generation:** Generate a reproducible synthetic banking transaction dataset.
2. **Data Cleaning:** Identify duplicate IDs, invalid records and orphan references.
3. **Feature Engineering:** Extract transaction velocity, amount deviation, geographic movement and risk indicators.
4. **Fraud Detection:** Apply five independent behavioral detection rules.
5. **Evaluation:** Calculate precision, recall, F1-score, false-positive rate and financial exposure intercepted.
6. **Database Integration:** Organize processed datasets using a dimensional Star Schema.
7. **Visualization:** Generate interactive dashboards and Power BI-ready analytical tables.
8. **Validation:** Verify analytical consistency and execute automated tests.

---

## 🔍 4. Fraud Detection Methodology

The system implements five complementary rule-based fraud detection techniques.

### R1. Velocity Burst Detection

**Objective:** Identify unusually frequent transactions occurring within a short time interval.

**Detection Logic:**

- At least 3 transactions on the same card.
- Transactions occurring within a rolling 10-minute window.
- 600-second threshold.
- Midnight-safe time calculations.

| Metric | Result |
|---|---:|
| Flagged Transactions | 92 |
| True Positives | 91 |
| False Positives | 1 |
| Precision | 98.91% |
| Recall | 15.17% |

### R2. Duplicate Swipe Detection

**Objective:** Detect repeated transaction attempts that may indicate duplicate processing or suspicious card usage.

**Detection Logic:**

- Same `card_id`.
- Same `merchant_id`.
- Same transaction amount.
- Repeated within 120 seconds.

| Metric | Result |
|---|---:|
| Flagged Transactions | 45 |
| True Positives | 45 |
| False Positives | 0 |
| Precision | 100.00% |
| Recall | 7.50% |

### R3. Impossible Travel Detection

**Objective:** Identify suspicious geographic movements between consecutive physical card-present transactions.

**Detection Logic:**

- Geographic distance exceeding 500 km OR a different country.
- Transactions occurring within 60 minutes.
- Calculated travel speed exceeding 800 km/h.

| Metric | Result |
|---|---:|
| Flagged Transactions | 224 |
| True Positives | 54 |
| False Positives | 170 |
| Precision | 24.11% |
| Recall | 9.00% |

### R4. High-Value Transaction Outlier

**Objective:** Detect unusually large transactions compared with an individual cardholder's historical spending behavior.

**Detection Logic:**

- Transaction amount ≥ $500.
- Card-level Z-score ≥ 3.0 OR transaction amount ≥ 5× card median.

| Metric | Result |
|---|---:|
| Flagged Transactions | 657 |
| True Positives | 279 |
| False Positives | 378 |
| Precision | 42.47% |
| Recall | 46.50% |
| Fraud Amount Captured | $284,595.60 |

### R5. Midnight High-Risk Card-Not-Present Detection

**Objective:** Identify potentially suspicious high-value online transactions during unusual hours.

**Detection Logic:**

- Transaction time between 00:00 and 04:59.
- Card-Not-Present (CNP) transaction.
- Transaction amount ≥ $250.
- High-risk Merchant Category Code (MCC).

| Metric | Result |
|---|---:|
| Flagged Transactions | 162 |
| True Positives | 122 |
| False Positives | 40 |
| Precision | 75.31% |
| Recall | 20.33% |

### Combined Fraud Rule Engine

A transaction is flagged when at least one fraud detection rule is triggered.

| Metric | Result |
|---|---:|
| Total Flagged | **1,030** |
| True Positives | **442** |
| False Positives | **588** |
| Precision | **42.91%** |
| Recall | **73.67%** |
| F1-Score | **54.23%** |
| Fraud Exposure Captured | **$325,335.49** |

**Important:** Individual rule results overlap. Therefore, their flagged counts and true positives must not be added together to derive combined performance. Combined metrics are calculated using unique flagged transactions.

---

## 📈 5. Fraud Analytics & Visual Insights

The project generates analytical visualizations to understand transaction behavior and fraud patterns.

### Rule Performance Analysis

![Rule Performance](docs/assets/rule_precision_recall.png)

This visualization compares the precision and recall of individual fraud detection rules, highlighting their effectiveness and trade-offs.

### Star Schema Data Model

![Star Schema](docs/assets/star_schema_diagram.png)

The dimensional model separates transaction facts from descriptive customer, card, merchant and time dimensions.

### Key Analytical Areas

- Fraud distribution and class imbalance.
- Transaction amount distribution.
- Card-level spending deviations.
- Merchant and category-level fraud patterns.
- Geographic transaction anomalies.
- Hourly and midnight transaction behavior.
- Rule-level precision and recall.
- Fraud exposure and financial impact.

---

## 🗄️ 6. Database Design & Oracle SQL Engineering

The project uses a dimensional Star Schema to support analytical queries and business intelligence reporting.

### Database Engineering Features

- DDL-based relational schema creation.
- Fact and dimension table design.
- SQL*Loader-based bulk data ingestion.
- Control file-based loading.
- Analytical window functions.
- Transaction sequencing using `LAG()`.
- Rolling time-window calculations using `RANGE`.
- SQL views for Power BI integration.
- Data aggregation and fraud pattern analysis.

### Star Schema Components

The dimensional model organizes transaction data into:

- **Fact Transactions:** Transaction-level measures, fraud labels, amounts and detection results.
- **Dim Customer:** Customer-related descriptive attributes.
- **Dim Card:** Card-related information and risk attributes.
- **Dim Merchant:** Merchant details and category information.
- **Dim Date:** Calendar-based analytical attributes.

### SQL Analytics

The SQL layer supports:

1. Transaction velocity analysis.
2. Duplicate transaction identification.
3. Card-level spending anomaly detection.
4. Sequential geographic transaction analysis.
5. Fraud aggregation and reporting.
6. Dashboard-ready analytical views.

**Database Note:** Oracle SQL is the target database implementation. SQLite 3.45+ is additionally used as an independent verification environment for supported analytical window-function logic.

---

## 🤖 7. Machine Learning Benchmarking

The project also includes a Machine Learning benchmarking stage to explore data-driven fraud detection alongside deterministic rule-based detection.

The ML workflow is designed around:

- Feature preparation.
- Imbalanced classification analysis.
- Training and evaluation.
- Fraud classification metrics.
- Comparison with rule-based detection.

Because fraud transactions represent only 1.199% of the clean dataset, accuracy alone is not a sufficient evaluation metric.

Precision, recall, F1-score and class-specific performance should be prioritized.

*Note: Refer to the generated evaluation outputs and notebook for the actual models, configurations and benchmark results.*

---

## 📊 8. Interactive Business Intelligence Dashboard

The project provides two visualization options.

### A. Interactive HTML Dashboard

**Location:** `dashboard/fraud_analytics_dashboard.html`

Features include:

- Interactive KPI cards.
- Region-based filtering.
- Merchant Category filtering.
- Transaction Channel filtering.
- Card Type filtering.
- Risk Tier filtering.
- Hourly transaction and midnight pattern analysis.
- Fraud rule evaluation table.
- Searchable 300-row alert drill-down.
- Transaction-level investigation support.

### B. Power BI Dashboard

**Location:** `powerbi/`

Power BI integration includes:

- Star Schema import-ready datasets.
- DAX analytical measures.
- Custom Power BI theme.
- Dashboard construction documentation.
- Fraud KPIs and business performance reporting.

**Build Guide:** `powerbi/POWERBI_BUILD_GUIDE.md`

---

## 🧪 9. Testing & Data Validation

Reliability and reproducibility are important components of the pipeline.

The project includes automated tests and independent SQL verification.

### Data Quality Validation

- Duplicate transaction ID detection.
- Invalid and orphan record identification.
- Data cleaning verification.
- Fraud label consistency.
- Class imbalance validation.
- Midnight boundary handling.

### Python-SQL Parity Validation

The project verifies Python and SQL analytical outputs across all **50,025 clean transactions**.

| Validation Metric | Result |
|---|---:|
| Transactions Verified | 50,025 |
| Python-SQL Mismatches | 0 |
| Parity Status | Passed |

The verification uses SQLite 3.45+ analytical window-function queries, including supported `RANGE` and `LAG` operations.

### Automated Test Suite

```bash
pytest -v
```

The test suite covers:

- Duplicate handling.
- Imbalanced fraud labels.
- Midnight-crossing transaction windows.
- Fraud rule behavior.
- SQL analytical parity.

---

## 📁 10. Repository Structure

```text
credit-card-fraud-analysis/
│
├── data/
│   ├── raw/
│   │   └── Raw 50,217-row transaction dataset
│   │
│   ├── processed/
│   │   ├── Cleaned Star Schema CSVs
│   │   ├── dq_quarantine.csv
│   │   └── Evaluation summaries
│   │
│   └── powerbi/
│       └── Power BI import-ready datasets
│
├── docs/
│   ├── 01_problem_statement_and_kpis.md
│   ├── 02_data_model_star_schema.md
│   ├── 03_data_quality_report.md
│   ├── 04_executive_insights_summary.md
│   ├── 05_demo_video_script.md
│   │
│   └── assets/
│       ├── star_schema_diagram.png
│       └── rule_precision_recall.png
│
├── notebooks/
│   └── 01_eda_cleaning_and_fraud_rules.ipynb
│
├── sql/
│   ├── oracle/
│   │   ├── 01_ddl_star_schema.sql
│   │   ├── 02_load_and_ctl.sql
│   │   ├── 03_fraud_velocity_queries.sql
│   │   └── 04_views_powerbi.sql
│   │
│   └── sqlite_verify/
│       └── SQLite verification queries
│
├── src/
│   ├── generate_dataset.py
│   ├── etl_clean_and_score.py
│   ├── sql_verifier.py
│   ├── load_to_oracle.py
│   └── build_diagrams_and_dashboard.py
│
├── dashboard/
│   └── fraud_analytics_dashboard.html
│
├── powerbi/
│   ├── dax_measures.dax
│   ├── powerbi_theme.json
│   └── POWERBI_BUILD_GUIDE.md
│
├── tests/
│   └── test_fraud_pipeline.py
│
├── requirements.txt
└── README.md
```

---

## ⚙️ 11. Installation & Quickstart

### Prerequisites

- Python 3.x
- pip
- Oracle Database (for Oracle deployment)
- Oracle SQL*Loader (for bulk loading)
- Power BI Desktop (optional)
- Git

### Step 1: Clone Repository

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd credit-card-fraud-analysis
```

### Step 2: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 3: Generate Transaction Dataset

```bash
python src/generate_dataset.py
```

Generates a reproducible synthetic dataset containing 50,217 raw transaction records using seed 42.

### Step 4: Run ETL & Fraud Detection

```bash
python src/etl_clean_and_score.py
```

Performs:

- Data cleaning.
- Duplicate removal.
- Data quality quarantine.
- Feature engineering.
- Five fraud detection rules.
- ML benchmarking.
- Star Schema export.

### Step 5: Verify Python-SQL Parity

```bash
python src/sql_verifier.py
```

Validates analytical consistency between Python and SQLite implementations.

### Step 6: Generate Dashboard & Visualizations

```bash
python src/build_diagrams_and_dashboard.py
```

Regenerates diagrams, analytical charts and the interactive HTML dashboard.

### Step 7: Run Automated Tests

```bash
pytest -v
```

### Step 8: Open Interactive Dashboard

Open the following file in any modern browser:

```text
dashboard/fraud_analytics_dashboard.html
```

### Step 9: Oracle Database Integration

Execute the Oracle SQL scripts in the following order:

```text
1. sql/oracle/01_ddl_star_schema.sql
2. sql/oracle/02_load_and_ctl.sql
3. sql/oracle/03_fraud_velocity_queries.sql
4. sql/oracle/04_views_powerbi.sql
```

Alternatively, use:

```bash
python src/load_to_oracle.py
```

*Oracle credentials, connection configuration and database prerequisites must be configured before loading.*

---

## 💡 12. Business Value & Key Insights

This project demonstrates how banking transaction data can be transformed into actionable fraud intelligence.

### Major Business Outcomes

**1. Fraud Risk Identification**

Identifies suspicious transaction behavior using five independent detection rules.

**2. Financial Exposure Monitoring**

Captures $325,335.49 of the total $350,424.28 labelled fraud exposure.

**3. Behavioral Anomaly Detection**

Identifies unusual transaction velocity, repeated swipes, geographic anomalies and high-value spending deviations.

**4. Operational Investigation Support**

Provides searchable alerts and interactive filters to support transaction-level investigation.

**5. Analytical Reliability**

Achieves zero Python-SQL mismatches across 50,025 verified clean transactions in the supported verification suite.

**6. Data-Driven Decision Making**

Makes fraud patterns, risk indicators and financial exposure accessible through business intelligence dashboards.

---

## 🚀 13. Future Enhancements

Potential next steps to extend the system:

- Advanced anomaly detection using Isolation Forest.
- XGBoost-based fraud classification.
- Model explainability using SHAP.
- Real-time transaction scoring using Kafka.
- Automated fraud alert prioritization.
- Advanced customer behavioral profiling.
- Production-grade Oracle deployment.
- Cloud-based analytics infrastructure.
- Model monitoring and fraud drift detection.
- Cost-sensitive threshold optimization.

---

## 🛠️ 14. Technology Stack

| Category | Technologies |
|---|---|
| Programming | Python |
| Data Processing | Pandas, NumPy |
| Machine Learning | Scikit-learn |
| Data Visualization | Matplotlib |
| Database | Oracle SQL, SQLite |
| Database Loading | SQL*Loader |
| Analytical SQL | Window Functions, LAG, RANGE |
| Data Modeling | Dimensional Modeling, Star Schema |
| Business Intelligence | Power BI, DAX |
| Interactive Visualization | HTML Dashboard |
| Testing | Pytest |
| Version Control | Git, GitHub |

---

## 👨‍💻 15. Project Highlights

This project demonstrates practical experience in:

- End-to-end data analytics pipeline development.
- Financial transaction data processing.
- Data quality engineering.
- Fraud detection and behavioral analytics.
- Imbalanced classification evaluation.
- Advanced SQL analytical querying.
- Dimensional database modeling.
- Python-SQL validation.
- Interactive dashboard development.
- Automated testing and reproducibility.

---

## 📌 Conclusion

The **Credit Card Transaction & Fraud Pattern Analysis** project demonstrates an end-to-end approach to financial fraud analytics by integrating Python, SQL, Machine Learning and Business Intelligence.

By processing 50,217 raw transactions, implementing five behavioral fraud detection rules, validating 50,025 clean records and capturing 92.84% of labelled fraud exposure by transaction value, the project showcases how data engineering and analytical techniques can support more effective financial risk monitoring.

**From Raw Banking Data to Actionable Fraud Intelligence.**

---

<p align="center">

**Built with Python | Oracle SQL | Machine Learning | Power BI**

*Turning Financial Data into Actionable Insights.*

</p>
