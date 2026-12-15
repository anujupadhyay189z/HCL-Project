"""
Production-ready Oracle Database Loader (python-oracledb).

Usage:
    set ORACLE_USER=fraud_dw
    set ORACLE_PASSWORD=your_password
    set ORACLE_DSN=localhost:1521/FREEPDB1
    python src/load_to_oracle.py
"""

from __future__ import annotations

import os
from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
PROC_DIR = BASE_DIR / "data" / "processed"


def load_star_schema_to_oracle() -> None:
    try:
        import oracledb  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "python-oracledb is not installed. Run `pip install oracledb` to load directly into Oracle."
        ) from exc

    user = os.environ["ORACLE_USER"]
    password = os.environ["ORACLE_PASSWORD"]
    dsn = os.environ["ORACLE_DSN"]

    conn = oracledb.connect(user=user, password=password, dsn=dsn)
    cur = conn.cursor()

    load_order = [
        ("DIM_CUSTOMER", "dim_customer.csv"),
        ("DIM_CARD", "dim_card.csv"),
        ("DIM_MERCHANT", "dim_merchant.csv"),
        ("DIM_DATE", "dim_date.csv"),
    ]

    for table_name, csv_name in load_order:
        df = pd.read_csv(PROC_DIR / csv_name)
        cols = list(df.columns)
        placeholders = ", ".join(f":{i+1}" for i in range(len(cols)))
        sql = f"INSERT INTO {table_name} ({', '.join(cols)}) VALUES ({placeholders})"
        cur.executemany(sql, df.where(df.notna(), None).values.tolist())
        print(f"Loaded {len(df):,} rows into {table_name}")

    fact_df = pd.read_csv(PROC_DIR / "fact_transactions.csv")
    fact_cols = [
        "transaction_id", "txn_timestamp", "txn_epoch_sec", "date_key", "txn_hour",
        "card_id", "customer_id", "merchant_id", "merchant_category",
        "city", "country_code", "region", "latitude", "longitude",
        "amount", "currency", "channel", "is_card_present",
        "txns_in_10min", "spend_in_10min", "seconds_since_prev_txn",
        "distance_from_prev_km", "implied_speed_kmh", "z_score_card",
        "amount_to_card_median", "is_iqr_outlier",
        "rule_velocity_burst", "rule_duplicate_swipe", "rule_impossible_travel",
        "rule_amount_outlier", "rule_midnight_high_risk", "rules_triggered_count",
        "is_flagged", "risk_score", "risk_tier", "triggered_rules_label",
        "is_fraud", "fraud_pattern",
    ]
    fact_sub = fact_df[fact_cols].copy()
    placeholders = ", ".join(
        f"TO_TIMESTAMP(:{i+1}, 'YYYY-MM-DD HH24:MI:SS')" if col == "txn_timestamp" else f":{i+1}"
        for i, col in enumerate(fact_cols)
    )
    sql_fact = f"INSERT INTO FACT_TRANSACTIONS ({', '.join(fact_cols)}) VALUES ({placeholders})"
    cur.executemany(sql_fact, fact_sub.where(fact_sub.notna(), None).values.tolist())
    conn.commit()
    print(f"Loaded {len(fact_sub):,} rows into FACT_TRANSACTIONS")

    cur.close()
    conn.close()


if __name__ == "__main__":
    load_star_schema_to_oracle()
