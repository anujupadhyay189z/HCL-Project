"""
SQLite Window-Function Verification Engine.

Loads the cleaned star-schema CSVs into an in-memory/file SQLite database,
executes SQL window-function queries (rolling 10-min RANGE frame, LAG duplicate
swipe, midnight crossing boundary verification, confusion matrix), and asserts
exact row-level parity against the Python fraud engine.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Dict

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
PROC_DIR = BASE_DIR / "data" / "processed"
SQL_FILE = BASE_DIR / "sql" / "sqlite_verify" / "verify_sql_logic.sql"
REPORTS_DIR = BASE_DIR / "reports"


def run_sql_verification(db_path: str = ":memory:") -> Dict[str, object]:
    conn = sqlite3.connect(db_path)

    for tbl in ["dim_customer", "dim_card", "dim_merchant", "dim_date", "fact_transactions"]:
        df = pd.read_csv(PROC_DIR / f"{tbl}.csv")
        df.to_sql(tbl, conn, if_exists="replace", index=False)

    query_text = SQL_FILE.read_text(encoding="utf-8")
    sql_df = pd.read_sql_query(query_text, conn)

    py_df = pd.read_csv(PROC_DIR / "fact_transactions.csv")
    merged = py_df.merge(sql_df, on="transaction_id", suffixes=("_py", "_sql"))

    r1_mismatches = int((merged["rule_velocity_burst"] != merged["sql_r1_velocity"]).sum())
    r2_mismatches = int((merged["rule_duplicate_swipe"] != merged["sql_r2_duplicate"]).sum())
    r5_mismatches = int((merged["rule_midnight_high_risk"] != merged["sql_r5_midnight"]).sum())
    vel_cnt_mismatches = int((merged["txns_in_10min"] != merged["sql_txns_in_10min"]).sum())

    # Midnight crossing verification query
    midnight_sql = """
    WITH seq AS (
        SELECT
            transaction_id,
            card_id,
            txn_timestamp,
            txn_hour,
            LAG(txn_timestamp) OVER (PARTITION BY card_id ORDER BY txn_timestamp, transaction_id) AS prev_ts,
            LAG(txn_hour) OVER (PARTITION BY card_id ORDER BY txn_timestamp, transaction_id) AS prev_hour,
            COUNT(*) OVER (
                PARTITION BY card_id
                ORDER BY txn_epoch_sec
                RANGE BETWEEN 600 PRECEDING AND CURRENT ROW
            ) AS sql_txns_10m,
            is_fraud
        FROM fact_transactions
    )
    SELECT transaction_id, card_id, prev_ts, txn_timestamp, sql_txns_10m, is_fraud
    FROM seq
    WHERE sql_txns_10m >= 3 AND prev_hour = 23 AND txn_hour = 0
    ORDER BY txn_timestamp;
    """
    midnight_crossings = pd.read_sql_query(midnight_sql, conn)

    # SQL confusion matrix on stored flags
    cm_sql = """
    SELECT
        COUNT(*) AS total_txns,
        SUM(is_fraud) AS labelled_fraud,
        SUM(is_flagged) AS flagged_txns,
        SUM(CASE WHEN is_flagged = 1 AND is_fraud = 1 THEN 1 ELSE 0 END) AS tp,
        SUM(CASE WHEN is_flagged = 1 AND is_fraud = 0 THEN 1 ELSE 0 END) AS fp,
        SUM(CASE WHEN is_flagged = 0 AND is_fraud = 1 THEN 1 ELSE 0 END) AS fn,
        ROUND(100.0 * SUM(CASE WHEN is_flagged = 1 AND is_fraud = 1 THEN 1 ELSE 0 END) / SUM(is_flagged), 2) AS precision_pct,
        ROUND(100.0 * SUM(CASE WHEN is_flagged = 1 AND is_fraud = 1 THEN 1 ELSE 0 END) / SUM(is_fraud), 2) AS recall_pct
    FROM fact_transactions;
    """
    cm_df = pd.read_sql_query(cm_sql, conn)
    conn.close()

    result = {
        "rows_verified": int(len(merged)),
        "txns_in_10min_mismatches": vel_cnt_mismatches,
        "rule_velocity_burst_mismatches": r1_mismatches,
        "rule_duplicate_swipe_mismatches": r2_mismatches,
        "rule_midnight_high_risk_mismatches": r5_mismatches,
        "midnight_crossing_burst_txns": int(len(midnight_crossings)),
        "sql_confusion_matrix": cm_df.iloc[0].to_dict(),
    }
    return result


def main() -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    res = run_sql_verification()
    with open(REPORTS_DIR / "sql_verification.json", "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2)

    print("SQL vs Python Verification Summary:")
    print(f"  Rows verified:               {res['rows_verified']:,}")
    print(f"  10-min window count diffs:   {res['txns_in_10min_mismatches']}")
    print(f"  R1 Velocity mismatches:      {res['rule_velocity_burst_mismatches']}")
    print(f"  R2 Duplicate mismatches:     {res['rule_duplicate_swipe_mismatches']}")
    print(f"  R5 Midnight mismatches:      {res['rule_midnight_high_risk_mismatches']}")
    print(f"  Midnight crossing bursts:    {res['midnight_crossing_burst_txns']}")
    print(f"  SQL Confusion Matrix:        {res['sql_confusion_matrix']}")


if __name__ == "__main__":
    main()
