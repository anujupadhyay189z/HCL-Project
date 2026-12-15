"""
Automated Pytest Suite for Project 7: Credit Card Transaction & Fraud Pattern Analysis.

Covers required Project 7 test cases:
  1. Imbalanced classes (~1.2% fraud rate) and Precision/Recall/F1 verification
  2. Duplicate transactions (raw transaction_id dedup + R2 rapid duplicate swipe <=120s)
  3. Midnight time edge cases (23:55 -> 00:02 continuous 10-min rolling window)
  4. Data-quality quarantine (orphan cards, negative/zero amounts, null imputation)
  5. Python vs SQL window-function parity (0 mismatches)
"""

from __future__ import annotations

import json
from pathlib import Path
import pandas as pd
import pytest

from src.etl_clean_and_score import (
    clean_transactions,
    compute_rolling_10min_velocity,
    engineer_features_and_rules,
)
from src.serve_dashboard import build_bootstrap_payload, score_simulated_transaction
from src.sql_verifier import run_sql_verification

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
PROC_DIR = BASE_DIR / "data" / "processed"
REPORTS_DIR = BASE_DIR / "reports"


def test_star_schema_files_exist_and_nonempty():
    required = [
        "dim_customer.csv",
        "dim_card.csv",
        "dim_merchant.csv",
        "dim_date.csv",
        "fact_transactions.csv",
        "fraud_evaluation_summary.csv",
        "dq_quarantine.csv",
    ]
    for fname in required:
        p = PROC_DIR / fname
        assert p.exists(), f"Missing processed file: {p}"
        df = pd.read_csv(p)
        assert len(df) > 0, f"Empty processed file: {p}"


def test_imbalanced_classes_and_metrics():
    fact = pd.read_csv(PROC_DIR / "fact_transactions.csv")
    fraud_rate = fact["is_fraud"].mean()
    # Severe class imbalance: fraud < 5%
    assert 0.005 <= fraud_rate <= 0.03, f"Expected imbalanced fraud rate, got {fraud_rate:.4f}"

    eval_df = pd.read_csv(PROC_DIR / "fraud_evaluation_summary.csv")
    # At least 3 fraud rules implemented (we have 5 + 1 combined row)
    assert len(eval_df) >= 6
    combined = eval_df.loc[eval_df["column_name"] == "is_flagged"].iloc[0]
    assert combined["precision_pct"] > 30.0
    assert combined["recall_pct"] > 65.0
    assert combined["true_positives"] + combined["false_negatives"] == fact["is_fraud"].sum()


def test_duplicate_transaction_id_dedup_and_rapid_swipe_rule():
    raw = pd.read_csv(RAW_DIR / "credit_card_transactions_raw.csv")
    fact = pd.read_csv(PROC_DIR / "fact_transactions.csv")
    # Raw had duplicate transaction_ids; cleaned fact must have 100% unique transaction_id
    assert raw["transaction_id"].duplicated().sum() > 0
    assert fact["transaction_id"].is_unique

    # Rapid duplicate swipe rule (R2) flags identical card+merchant+amount within 120s
    dup_flags = fact[fact["rule_duplicate_swipe"] == 1]
    assert len(dup_flags) >= 40
    assert (dup_flags["seconds_since_prev_txn"] <= 120).all()


def test_midnight_crossing_velocity_edge_case():
    """Unit test: 3 txns on same card at 23:55:10, 23:58:40, and 00:02:15 next day must be counted as burst."""
    synthetic = pd.DataFrame([
        {
            "transaction_id": "T1", "txn_timestamp": "2026-08-10 23:55:10",
            "card_id": "CARD-0001", "customer_id": "CUST-0001", "merchant_id": "MERCH-0001",
            "merchant_category": "Online Retail", "city": "New York", "country_code": "US",
            "region": "Northeast", "latitude": 40.71, "longitude": -74.00,
            "amount": 50.0, "currency": "USD", "channel": "Online",
            "is_card_present": 0, "is_fraud": 1, "fraud_pattern": "Velocity_Burst",
        },
        {
            "transaction_id": "T2", "txn_timestamp": "2026-08-10 23:58:40",
            "card_id": "CARD-0001", "customer_id": "CUST-0001", "merchant_id": "MERCH-0002",
            "merchant_category": "Online Retail", "city": "New York", "country_code": "US",
            "region": "Northeast", "latitude": 40.71, "longitude": -74.00,
            "amount": 60.0, "currency": "USD", "channel": "Online",
            "is_card_present": 0, "is_fraud": 1, "fraud_pattern": "Velocity_Burst",
        },
        {
            "transaction_id": "T3", "txn_timestamp": "2026-08-11 00:02:15",
            "card_id": "CARD-0001", "customer_id": "CUST-0001", "merchant_id": "MERCH-0003",
            "merchant_category": "Online Retail", "city": "New York", "country_code": "US",
            "region": "Northeast", "latitude": 40.71, "longitude": -74.00,
            "amount": 70.0, "currency": "USD", "channel": "Online",
            "is_card_present": 0, "is_fraud": 1, "fraud_pattern": "Velocity_Burst",
        },
    ])
    synthetic["txn_timestamp"] = pd.to_datetime(synthetic["txn_timestamp"])
    scored = engineer_features_and_rules(synthetic)
    assert list(scored["txns_in_10min"]) == [1, 2, 3]
    assert scored.loc[2, "rule_velocity_burst"] == 1
    assert scored.loc[2, "txn_hour"] == 0

    # Also verify midnight crossing bursts exist in full processed dataset
    fact = pd.read_csv(PROC_DIR / "fact_transactions.csv")
    midnight_vel = fact[(fact["rule_velocity_burst"] == 1) & (fact["txn_hour"] == 0)]
    assert len(midnight_vel) >= 5


def test_data_quality_remediation_and_quarantine():
    fact = pd.read_csv(PROC_DIR / "fact_transactions.csv")
    quarantine = pd.read_csv(PROC_DIR / "dq_quarantine.csv")

    assert (fact["amount"] > 0).all()
    assert fact["merchant_category"].isna().sum() == 0
    assert fact["city"].isna().sum() == 0
    assert fact["country_code"].isna().sum() == 0

    assert set(quarantine["quarantine_reason"]).issuperset({"ORPHAN_CARD_ID", "NEGATIVE_AMOUNT", "ZERO_AMOUNT"})


def test_python_and_sql_window_parity():
    res = run_sql_verification()
    assert res["rows_verified"] == 50025
    assert res["txns_in_10min_mismatches"] == 0
    assert res["rule_velocity_burst_mismatches"] == 0
    assert res["rule_duplicate_swipe_mismatches"] == 0
    assert res["rule_midnight_high_risk_mismatches"] == 0
    assert res["midnight_crossing_burst_txns"] >= 5


def test_web_portal_bootstrap_and_simulator():
    payload = json.loads(build_bootstrap_payload().decode("utf-8"))
    assert len(payload["data"]["a"]) == 50025
    assert len(payload["drilldown"]) > 0
    assert len(payload["quarantine"]) == 67

    # Midnight velocity burst simulation must flag R1 + R5
    burst = score_simulated_transaction({
        "amount": 350, "txn_hour": 1, "is_card_present": 0,
        "merchant_category": "Electronics & Gadgets", "txns_in_10min": 4,
    })
    assert burst["is_flagged"] == 1
    assert "R1:Velocity_Burst" in burst["triggered_rules"]
    assert "R5:Midnight_HighRisk" in burst["triggered_rules"]

    # Normal grocery swipe must clear
    normal = score_simulated_transaction({
        "amount": 42, "txn_hour": 16, "is_card_present": 1,
        "merchant_category": "Grocery & Supermarkets", "txns_in_10min": 1,
        "card_avg_amt": 55, "card_median_amt": 45,
    })
    assert normal["is_flagged"] == 0
    assert normal["risk_tier"] == "Low"
