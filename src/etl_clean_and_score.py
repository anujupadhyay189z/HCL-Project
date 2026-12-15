"""
ETL Cleaning, Star-Schema Construction, Statistical Outlier & Rule-Based Fraud Engine.

Reads raw CSVs from data/raw/, performs comprehensive data quality cleaning &
quarantine, engineers velocity/geo/statistical features (handling midnight
boundaries cleanly), applies 5 domain fraud rules + ML benchmark, evaluates
precision/recall/F1 against labelled fraud, and exports Star Schema tables to
data/processed/ and data/powerbi/.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.preprocessing import StandardScaler

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
PROC_DIR = BASE_DIR / "data" / "processed"
PBI_DIR = BASE_DIR / "data" / "powerbi"
REPORTS_DIR = BASE_DIR / "reports"

HIGH_RISK_MCCS = {
    "Online Retail",
    "Electronics & Gadgets",
    "Travel & Airlines",
    "Digital Goods & Gaming",
    "Luxury & Jewelry",
}


def haversine_km(lat1: np.ndarray, lon1: np.ndarray, lat2: np.ndarray, lon2: np.ndarray) -> np.ndarray:
    """Vectorized Haversine distance in kilometers."""
    r = 6371.0
    lat1_r = np.radians(lat1)
    lon1_r = np.radians(lon1)
    lat2_r = np.radians(lat2)
    lon2_r = np.radians(lon2)
    dlat = lat2_r - lat1_r
    dlon = lon2_r - lon1_r
    a = np.sin(dlat / 2.0) ** 2 + np.cos(lat1_r) * np.cos(lat2_r) * np.sin(dlon / 2.0) ** 2
    c = 2.0 * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))
    return r * c


def parse_mixed_timestamp(series: pd.Series) -> pd.Series:
    """Standardize mixed ISO-8601 and DD/MM/YYYY timestamp strings."""
    cleaned = series.astype(str).str.strip()
    parsed = pd.to_datetime(cleaned, format="%Y-%m-%d %H:%M:%S", errors="coerce")
    mask_na = parsed.isna()
    if mask_na.any():
        parsed.loc[mask_na] = pd.to_datetime(
            cleaned.loc[mask_na], format="%d/%m/%Y %H:%M:%S", errors="coerce"
        )
    mask_na2 = parsed.isna()
    if mask_na2.any():
        parsed.loc[mask_na2] = pd.to_datetime(cleaned.loc[mask_na2], errors="coerce")
    return parsed


def normalize_channel(val: str) -> str:
    s = str(val).strip().lower()
    mapping = {
        "online": "Online",
        "pos chip": "POS Chip",
        "contactless": "Contactless",
        "mobile app": "Mobile App",
    }
    return mapping.get(s, str(val).strip().title())


def clean_transactions(
    raw_txns: pd.DataFrame,
    cards: pd.DataFrame,
    merchants: pd.DataFrame,
) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, int]]:
    """Clean raw transactions and return (clean_df, quarantine_df, dq_audit_counts)."""
    dq_stats: Dict[str, int] = {
        "raw_row_count": int(len(raw_txns)),
    }

    df = raw_txns.copy()

    # 1. Standardize timestamps & track non-ISO formats fixed
    raw_ts_str = df["txn_timestamp"].astype(str)
    non_iso_count = int((~raw_ts_str.str.match(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")).sum())
    df["txn_timestamp"] = parse_mixed_timestamp(df["txn_timestamp"])
    invalid_ts_count = int(df["txn_timestamp"].isna().sum())
    dq_stats["malformed_timestamps_standardized"] = non_iso_count - invalid_ts_count
    dq_stats["unparseable_timestamps_dropped"] = invalid_ts_count

    # 2. Deduplicate exact transaction_id rows
    before_dedup = len(df)
    df = df.drop_duplicates(subset=["transaction_id"], keep="first").copy()
    dq_stats["duplicate_transaction_ids_removed"] = int(before_dedup - len(df))

    # 3. Channel whitespace/casing normalization
    channel_norm = df["channel"].map(normalize_channel)
    dq_stats["channel_values_normalized"] = int((df["channel"].astype(str) != channel_norm).sum())
    df["channel"] = channel_norm

    # 4. Impute missing merchant_category, city, country_code from dim_merchant
    merch_lookup = merchants.set_index("merchant_id")
    null_mcc_before = int(df["merchant_category"].isna().sum())
    null_city_before = int(df["city"].isna().sum())
    null_country_before = int(df["country_code"].isna().sum())

    df["merchant_category"] = df["merchant_category"].fillna(df["merchant_id"].map(merch_lookup["merchant_category"]))
    df["city"] = df["city"].fillna(df["merchant_id"].map(merch_lookup["city"]))
    df["country_code"] = df["country_code"].fillna(df["merchant_id"].map(merch_lookup["country_code"]))
    df["region"] = df["region"].fillna(df["merchant_id"].map(merch_lookup["region"]))
    df["merchant_risk_tier"] = df["merchant_id"].map(merch_lookup["merchant_risk_tier"]).fillna("Medium")

    dq_stats["missing_merchant_category_imputed"] = null_mcc_before - int(df["merchant_category"].isna().sum())
    dq_stats["missing_city_imputed"] = null_city_before - int(df["city"].isna().sum())
    dq_stats["missing_country_imputed"] = null_country_before - int(df["country_code"].isna().sum())

    # 5. Quarantine invalid records: unparseable timestamp, orphan card_id, non-positive amount
    valid_cards = set(cards["card_id"])
    orphan_mask = ~df["card_id"].isin(valid_cards)
    neg_amt_mask = df["amount"] < 0
    zero_amt_mask = df["amount"] == 0
    ts_bad_mask = df["txn_timestamp"].isna()

    dq_stats["orphan_card_rows_quarantined"] = int(orphan_mask.sum())
    dq_stats["negative_amount_rows_quarantined"] = int(neg_amt_mask.sum())
    dq_stats["zero_amount_rows_quarantined"] = int(zero_amt_mask.sum())

    quarantine_mask = orphan_mask | neg_amt_mask | zero_amt_mask | ts_bad_mask
    quarantine_df = df.loc[quarantine_mask].copy()
    quarantine_df["quarantine_reason"] = np.where(
        orphan_mask.loc[quarantine_mask],
        "ORPHAN_CARD_ID",
        np.where(
            neg_amt_mask.loc[quarantine_mask],
            "NEGATIVE_AMOUNT",
            np.where(zero_amt_mask.loc[quarantine_mask], "ZERO_AMOUNT", "INVALID_TIMESTAMP"),
        ),
    )

    clean_df = df.loc[~quarantine_mask].copy()
    clean_df = clean_df.sort_values(["card_id", "txn_timestamp", "transaction_id"]).reset_index(drop=True)
    dq_stats["clean_valid_row_count"] = int(len(clean_df))
    dq_stats["quarantined_row_count"] = int(len(quarantine_df))
    dq_stats["clean_fraud_count"] = int(clean_df["is_fraud"].sum())
    dq_stats["clean_legit_count"] = int((clean_df["is_fraud"] == 0).sum())
    dq_stats["clean_fraud_rate_pct"] = round(float(clean_df["is_fraud"].mean() * 100.0), 4)

    return clean_df, quarantine_df, dq_stats


def compute_rolling_10min_velocity(df: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray]:
    """
    Exact two-pointer rolling 10-minute (600s) window per card_id.
    Operates on sorted (card_id, txn_timestamp) epoch seconds so midnight
    crossings (23:55 -> 00:02) are handled continuously without date resets.
    """
    n = len(df)
    txns_in_10m = np.ones(n, dtype=np.int32)
    spend_in_10m = np.zeros(n, dtype=np.float64)

    cards = df["card_id"].to_numpy()
    epochs = (
        (df["txn_timestamp"] - pd.Timestamp("1970-01-01"))
        .dt.total_seconds()
        .astype("int64")
        .to_numpy()
    )
    amounts = df["amount"].to_numpy(dtype=np.float64)

    start = 0
    running_sum = 0.0
    for i in range(n):
        if i == 0 or cards[i] != cards[i - 1]:
            start = i
            running_sum = amounts[i]
        else:
            running_sum += amounts[i]
            while epochs[i] - epochs[start] > 600:
                running_sum -= amounts[start]
                start += 1
        txns_in_10m[i] = i - start + 1
        spend_in_10m[i] = round(running_sum, 2)

    return txns_in_10m, spend_in_10m


def engineer_features_and_rules(df: pd.DataFrame) -> pd.DataFrame:
    """Compute velocity, geo, statistical outlier features and apply 5 fraud rules."""
    out = df.sort_values(["card_id", "txn_timestamp", "transaction_id"]).reset_index(drop=True)
    out["txn_epoch_sec"] = (
        (out["txn_timestamp"] - pd.Timestamp("1970-01-01"))
        .dt.total_seconds()
        .astype("int64")
    )
    out["txn_hour"] = out["txn_timestamp"].dt.hour
    out["date_key"] = out["txn_timestamp"].dt.strftime("%Y%m%d").astype(int)

    # 1. Rolling 10-minute velocity per card (midnight-safe)
    txns_10m, spend_10m = compute_rolling_10min_velocity(out)
    out["txns_in_10min"] = txns_10m
    out["spend_in_10min"] = spend_10m

    # 2. Lag features per card for duplicate swipe & impossible travel
    g_card = out.groupby("card_id", sort=False)
    prev_epoch = g_card["txn_epoch_sec"].shift(1)
    out["seconds_since_prev_txn"] = (out["txn_epoch_sec"] - prev_epoch).fillna(999999).astype("int64")

    prev_merchant = g_card["merchant_id"].shift(1)
    prev_amount = g_card["amount"].shift(1)
    prev_country = g_card["country_code"].shift(1)
    prev_card_present = g_card["is_card_present"].shift(1)
    prev_lat = g_card["latitude"].shift(1)
    prev_lon = g_card["longitude"].shift(1)

    # Distance from previous txn on same card
    dist_km = np.where(
        prev_lat.notna(),
        haversine_km(
            prev_lat.fillna(0).to_numpy(),
            prev_lon.fillna(0).to_numpy(),
            out["latitude"].to_numpy(),
            out["longitude"].to_numpy(),
        ),
        0.0,
    )
    out["distance_from_prev_km"] = np.round(dist_km, 2)
    hours_elapsed = np.maximum(out["seconds_since_prev_txn"].to_numpy() / 3600.0, 1.0 / 3600.0)
    out["implied_speed_kmh"] = np.where(
        prev_lat.notna() & (out["seconds_since_prev_txn"] <= 7200),
        np.round(out["distance_from_prev_km"] / hours_elapsed, 1),
        0.0,
    )

    # 3. Statistical outlier features (card-level Z-score, median ratio, MCC IQR)
    card_stats = out.groupby("card_id")["amount"].agg(["mean", "std", "median"]).rename(
        columns={"mean": "card_avg_amt", "std": "card_std_amt", "median": "card_median_amt"}
    )
    out = out.merge(card_stats, on="card_id", how="left")
    safe_std = out["card_std_amt"].fillna(0.0).clip(lower=15.0)
    out["z_score_card"] = np.round((out["amount"] - out["card_avg_amt"]) / safe_std, 3)
    out["amount_to_card_median"] = np.round(out["amount"] / out["card_median_amt"].clip(lower=1.0), 2)

    mcc_q = out.groupby("merchant_category")["amount"].quantile([0.25, 0.75]).unstack()
    mcc_q["mcc_iqr_upper"] = mcc_q[0.75] + 1.5 * (mcc_q[0.75] - mcc_q[0.25])
    out["mcc_iqr_upper"] = out["merchant_category"].map(mcc_q["mcc_iqr_upper"])
    out["is_iqr_outlier"] = (out["amount"] > out["mcc_iqr_upper"]).astype(int)

    # 4. Five Domain Fraud Rules
    # Rule 1: High-Velocity Burst (>= 3 transactions on same card within 10 minutes)
    out["rule_velocity_burst"] = (out["txns_in_10min"] >= 3).astype(int)

    # Rule 2: Duplicate Swipe (identical card + merchant + amount within 120 seconds)
    out["rule_duplicate_swipe"] = (
        (out["merchant_id"] == prev_merchant)
        & (out["amount"] == prev_amount)
        & (out["seconds_since_prev_txn"] <= 120)
    ).astype(int)

    # Rule 3: Impossible Travel (physical card-present hop >500 km or diff country within 60 mins & >800 km/h)
    out["rule_impossible_travel"] = (
        prev_country.notna()
        & (out["is_card_present"] == 1)
        & (prev_card_present == 1)
        & (out["seconds_since_prev_txn"] <= 3600)
        & ((out["country_code"] != prev_country) | (out["distance_from_prev_km"] > 500.0))
        & (out["implied_speed_kmh"] > 800.0)
    ).astype(int)

    # Rule 4: High-Value Statistical Outlier (amount >= $500 and (Z >= 3.0 or >= 5x card median))
    out["rule_amount_outlier"] = (
        (out["amount"] >= 500.0)
        & ((out["z_score_card"] >= 3.0) | (out["amount_to_card_median"] >= 5.0))
    ).astype(int)

    # Rule 5: Midnight High-Risk CNP (00:00-04:59, CNP, >= $250, High-risk MCC)
    out["rule_midnight_high_risk"] = (
        (out["txn_hour"].between(0, 4))
        & (out["is_card_present"] == 0)
        & (out["amount"] >= 250.0)
        & (out["merchant_category"].isin(HIGH_RISK_MCCS))
    ).astype(int)

    rule_cols = [
        "rule_velocity_burst",
        "rule_duplicate_swipe",
        "rule_impossible_travel",
        "rule_amount_outlier",
        "rule_midnight_high_risk",
    ]
    out["rules_triggered_count"] = out[rule_cols].sum(axis=1)
    out["is_flagged"] = (out["rules_triggered_count"] >= 1).astype(int)

    # Composite Risk Score (0-100)
    raw_score = (
        out["rule_impossible_travel"] * 45
        + out["rule_velocity_burst"] * 40
        + out["rule_duplicate_swipe"] * 38
        + out["rule_amount_outlier"] * 32
        + out["rule_midnight_high_risk"] * 30
        + np.clip(out["z_score_card"], 0, 5) * 4
    )
    out["risk_score"] = np.clip(np.round(raw_score, 1), 0, 100)
    out["risk_tier"] = np.select(
        [
            out["risk_score"] >= 70,
            out["risk_score"] >= 40,
            out["risk_score"] >= 15,
        ],
        ["Critical", "High", "Medium"],
        default="Low",
    )

    # Human-readable triggered rule label for Power BI drill-down
    def _primary_rule(row: pd.Series) -> str:
        labels = []
        if row["rule_velocity_burst"]:
            labels.append("R1:Velocity_Burst")
        if row["rule_duplicate_swipe"]:
            labels.append("R2:Duplicate_Swipe")
        if row["rule_impossible_travel"]:
            labels.append("R3:Impossible_Travel")
        if row["rule_amount_outlier"]:
            labels.append("R4:Amount_Outlier")
        if row["rule_midnight_high_risk"]:
            labels.append("R5:Midnight_HighRisk")
        return " | ".join(labels) if labels else "None"

    out["triggered_rules_label"] = out.apply(_primary_rule, axis=1)
    return out


def evaluate_rules_and_ml(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, object]]:
    """Compute precision/recall/F1 per rule, combined rule engine, and ML benchmarks."""
    y_true = df["is_fraud"].to_numpy()
    eval_rows: List[Dict[str, object]] = []

    eval_targets = [
        ("R1: Velocity Burst (>=3 txns / 10m)", "rule_velocity_burst"),
        ("R2: Duplicate Swipe (<=120s same amt)", "rule_duplicate_swipe"),
        ("R3: Impossible Travel (>800 km/h)", "rule_impossible_travel"),
        ("R4: High-Value Outlier (Z>=3 or 5x med)", "rule_amount_outlier"),
        ("R5: Midnight High-Risk CNP (00-04h)", "rule_midnight_high_risk"),
        ("Combined Rule Engine (Any Rule)", "is_flagged"),
    ]

    for label, col in eval_targets:
        y_pred = df[col].to_numpy()
        tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
        prec = precision_score(y_true, y_pred, zero_division=0)
        rec = recall_score(y_true, y_pred, zero_division=0)
        f1 = f1_score(y_true, y_pred, zero_division=0)
        fpr = fp / max(fp + tn, 1)
        flagged_amt = float(df.loc[y_pred == 1, "amount"].sum())
        tp_amt = float(df.loc[(y_pred == 1) & (y_true == 1), "amount"].sum())
        eval_rows.append(
            {
                "rule_name": label,
                "column_name": col,
                "flagged_count": int(y_pred.sum()),
                "labelled_fraud_count": int(y_true.sum()),
                "true_positives": int(tp),
                "false_positives": int(fp),
                "false_negatives": int(fn),
                "true_negatives": int(tn),
                "precision_pct": round(prec * 100, 2),
                "recall_pct": round(rec * 100, 2),
                "f1_score_pct": round(f1 * 100, 2),
                "false_positive_rate_pct": round(fpr * 100, 4),
                "flagged_amount_usd": round(flagged_amt, 2),
                "fraud_prevented_usd": round(tp_amt, 2),
            }
        )

    # Time-based 70/30 ML benchmark (Logistic Regression + Isolation Forest)
    df_sorted = df.sort_values("txn_timestamp").reset_index(drop=True)
    split_idx = int(len(df_sorted) * 0.70)
    feat_cols = [
        "amount",
        "txns_in_10min",
        "spend_in_10min",
        "seconds_since_prev_txn",
        "distance_from_prev_km",
        "implied_speed_kmh",
        "z_score_card",
        "amount_to_card_median",
        "is_card_present",
        "txn_hour",
    ]
    X = df_sorted[feat_cols].fillna(0.0).to_numpy()
    y = df_sorted["is_fraud"].to_numpy()

    X_train, X_test = X[:split_idx], X[split_idx:]
    y_train, y_test = y[:split_idx], y[split_idx:]

    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train)
    X_test_s = scaler.transform(X_test)

    lr = LogisticRegression(class_weight="balanced", max_iter=1000, random_state=42)
    lr.fit(X_train_s, y_train)
    lr_prob = lr.predict_proba(X_test_s)[:, 1]
    lr_pred = (lr_prob >= 0.5).astype(int)

    iso = IsolationForest(contamination=float(y_train.mean()), random_state=42, n_jobs=-1)
    iso.fit(X_train_s)
    iso_pred = (iso.predict(X_test_s) == -1).astype(int)

    # Rule engine on identical test slice for apples-to-apples comparison
    rule_test_pred = df_sorted.iloc[split_idx:]["is_flagged"].to_numpy()

    ml_comparison = {
        "test_rows": int(len(y_test)),
        "test_fraud_count": int(y_test.sum()),
        "rule_engine_test": {
            "precision_pct": round(precision_score(y_test, rule_test_pred, zero_division=0) * 100, 2),
            "recall_pct": round(recall_score(y_test, rule_test_pred, zero_division=0) * 100, 2),
            "f1_pct": round(f1_score(y_test, rule_test_pred, zero_division=0) * 100, 2),
        },
        "logistic_regression_balanced": {
            "precision_pct": round(precision_score(y_test, lr_pred, zero_division=0) * 100, 2),
            "recall_pct": round(recall_score(y_test, lr_pred, zero_division=0) * 100, 2),
            "f1_pct": round(f1_score(y_test, lr_pred, zero_division=0) * 100, 2),
            "roc_auc": round(roc_auc_score(y_test, lr_prob), 4),
            "pr_auc": round(average_precision_score(y_test, lr_prob), 4),
        },
        "isolation_forest_unsupervised": {
            "precision_pct": round(precision_score(y_test, iso_pred, zero_division=0) * 100, 2),
            "recall_pct": round(recall_score(y_test, iso_pred, zero_division=0) * 100, 2),
            "f1_pct": round(f1_score(y_test, iso_pred, zero_division=0) * 100, 2),
        },
    }

    return pd.DataFrame(eval_rows), ml_comparison


def build_dim_date(txns: pd.DataFrame) -> pd.DataFrame:
    dates = pd.date_range(
        txns["txn_timestamp"].dt.normalize().min(),
        txns["txn_timestamp"].dt.normalize().max(),
        freq="D",
    )
    return pd.DataFrame(
        {
            "date_key": dates.strftime("%Y%m%d").astype(int),
            "full_date": dates.strftime("%Y-%m-%d"),
            "year": dates.year,
            "quarter": "Q" + dates.quarter.astype(str),
            "month_num": dates.month,
            "month_name": dates.strftime("%b %Y"),
            "day_of_month": dates.day,
            "day_of_week_num": dates.dayofweek + 1,
            "day_name": dates.strftime("%A"),
            "is_weekend": dates.dayofweek.isin([5, 6]).astype(int),
        }
    )


def main() -> None:
    PROC_DIR.mkdir(parents=True, exist_ok=True)
    PBI_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    customers = pd.read_csv(RAW_DIR / "customers_raw.csv")
    cards = pd.read_csv(RAW_DIR / "cards_raw.csv")
    merchants = pd.read_csv(RAW_DIR / "merchants_raw.csv")
    raw_txns = pd.read_csv(RAW_DIR / "credit_card_transactions_raw.csv")

    clean_df, quarantine_df, dq_stats = clean_transactions(raw_txns, cards, merchants)
    scored_df = engineer_features_and_rules(clean_df)
    eval_df, ml_comparison = evaluate_rules_and_ml(scored_df)
    dim_date = build_dim_date(scored_df)

    # Format timestamp nicely for CSV / Oracle / Power BI
    fact_out = scored_df.copy()
    fact_out["txn_timestamp"] = fact_out["txn_timestamp"].dt.strftime("%Y-%m-%d %H:%M:%S")

    # Save star schema to both processed/ and powerbi/
    tables = {
        "dim_customer.csv": customers,
        "dim_card.csv": cards,
        "dim_merchant.csv": merchants,
        "dim_date.csv": dim_date,
        "fact_transactions.csv": fact_out,
        "fraud_evaluation_summary.csv": eval_df,
    }
    for fname, tdf in tables.items():
        tdf.to_csv(PROC_DIR / fname, index=False)
        tdf.to_csv(PBI_DIR / fname, index=False)

    quarantine_df.to_csv(PROC_DIR / "dq_quarantine.csv", index=False)

    # Breakdown by fraud pattern & category for insights
    pattern_summary = (
        fact_out.groupby("fraud_pattern")
        .agg(
            txn_count=("transaction_id", "count"),
            flagged_count=("is_flagged", "sum"),
            total_amount=("amount", "sum"),
        )
        .reset_index()
        .to_dict(orient="records")
    )
    midnight_crossings = int(
        fact_out[
            (fact_out["rule_velocity_burst"] == 1)
            & (fact_out["txn_hour"].isin([23, 0]))
        ].shape[0]
    )

    metrics_payload = {
        "data_quality": dq_stats,
        "portfolio_kpis": {
            "total_clean_transactions": int(len(fact_out)),
            "total_spend_usd": round(float(fact_out["amount"].sum()), 2),
            "labelled_fraud_count": int(fact_out["is_fraud"].sum()),
            "labelled_fraud_usd": round(float(fact_out.loc[fact_out["is_fraud"] == 1, "amount"].sum()), 2),
            "fraud_rate_pct": round(float(fact_out["is_fraud"].mean() * 100), 3),
            "flagged_count": int(fact_out["is_flagged"].sum()),
            "flagged_rate_pct": round(float(fact_out["is_flagged"].mean() * 100), 3),
            "midnight_window_velocity_alerts": midnight_crossings,
        },
        "rule_evaluation": eval_df.to_dict(orient="records"),
        "ml_comparison": ml_comparison,
        "fraud_pattern_breakdown": pattern_summary,
    }

    with open(REPORTS_DIR / "pipeline_metrics.json", "w", encoding="utf-8") as f:
        json.dump(metrics_payload, f, indent=2)

    print("ETL & Fraud Scoring Complete:")
    print(f"  Raw rows: {dq_stats['raw_row_count']:,} -> Clean: {dq_stats['clean_valid_row_count']:,} (Quarantined: {dq_stats['quarantined_row_count']:,})")
    print(f"  Labelled Fraud: {dq_stats['clean_fraud_count']:,} ({dq_stats['clean_fraud_rate_pct']:.3f}%)")
    comb = eval_df.iloc[-1]
    print(
        f"  Combined Rule Engine -> Flagged: {comb['flagged_count']:,} | TP: {comb['true_positives']:,} | "
        f"FP: {comb['false_positives']:,} | Precision: {comb['precision_pct']}% | Recall: {comb['recall_pct']}% | F1: {comb['f1_score_pct']}%"
    )


if __name__ == "__main__":
    main()
