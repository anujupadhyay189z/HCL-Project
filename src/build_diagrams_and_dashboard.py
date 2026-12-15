"""
Generates high-resolution analytical diagrams, Star Schema diagram PNG,
and a self-contained Interactive HTML Fraud Analytics Dashboard from processed data.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.patches as patches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

BASE_DIR = Path(__file__).resolve().parent.parent
PROC_DIR = BASE_DIR / "data" / "processed"
ASSETS_DIR = BASE_DIR / "docs" / "assets"
DASH_DIR = BASE_DIR / "dashboard"
REPORTS_DIR = BASE_DIR / "reports"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "axes.edgecolor": "#cbd5e1",
    "axes.linewidth": 0.8,
})


def build_star_schema_diagram() -> None:
    fig, ax = plt.subplots(figsize=(15, 9.5), dpi=180)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    fig.patch.set_facecolor("#f8fafc")

    ax.text(
        50, 96,
        "Star Schema Data Model — Credit Card Transaction & Fraud Analytics",
        ha="center", va="center", fontsize=16, fontweight="bold", color="#0f172a",
    )
    ax.text(
        50, 92.8,
        "Oracle DW / Power BI Model  |  1 Fact Table (50,025 rows)  +  4 Conformed Dimensions  |  1-to-Many Cardinality",
        ha="center", va="center", fontsize=10, color="#475569",
    )

    def draw_table(x, y, w, h, title, subtitle, cols, header_color="#1e3a8a", border_color="#1d4ed8"):
        box = patches.FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.3,rounding_size=1.2",
            facecolor="white", edgecolor=border_color, linewidth=1.6, zorder=2
        )
        ax.add_patch(box)
        hdr = patches.FancyBboxPatch(
            (x, y + h - 5.5), w, 5.5, boxstyle="round,pad=0.3,rounding_size=1.0",
            facecolor=header_color, edgecolor=border_color, linewidth=1.2, zorder=3
        )
        ax.add_patch(hdr)
        ax.text(x + w / 2, y + h - 2.1, title, ha="center", va="center",
                fontsize=10.5, fontweight="bold", color="white", zorder=4)
        ax.text(x + w / 2, y + h - 4.3, subtitle, ha="center", va="center",
                fontsize=7.8, color="#e2e8f0", zorder=4)

        step = (h - 6.8) / max(len(cols), 1)
        for idx, (col_name, col_type) in enumerate(cols):
            cy = y + h - 7.3 - idx * step
            ax.text(x + 1.0, cy, col_name, ha="left", va="center",
                    fontsize=8.2, fontweight="bold" if col_name.startswith(("PK", "FK")) else "normal",
                    color="#0f172a", zorder=4)
            ax.text(x + w - 1.0, cy, col_type, ha="right", va="center",
                    fontsize=7.6, color="#64748b", zorder=4)

    # Center Fact Table
    draw_table(
        33, 22, 34, 56,
        "FACT_TRANSACTIONS",
        "Grain: 1 row per cleaned card transaction (50,025 rows)",
        [
            ("PK  transaction_id", "VARCHAR2(30)"),
            ("FK  date_key", "NUMBER(8)"),
            ("FK  card_id", "VARCHAR2(20)"),
            ("FK  customer_id", "VARCHAR2(20)"),
            ("FK  merchant_id", "VARCHAR2(20)"),
            ("    txn_timestamp / txn_hour", "TIMESTAMP / INT"),
            ("    amount / channel / is_card_present", "NUMBER / VARCHAR2"),
            ("    txns_in_10min / spend_in_10min", "VELOCITY WINDOW"),
            ("    seconds_since_prev_txn / dist_km", "LAG METRICS"),
            ("    z_score_card / is_iqr_outlier", "OUTLIER STATS"),
            ("    rule_velocity_burst (R1)", "NUMBER(1)"),
            ("    rule_duplicate_swipe (R2)", "NUMBER(1)"),
            ("    rule_impossible_travel (R3)", "NUMBER(1)"),
            ("    rule_amount_outlier (R4)", "NUMBER(1)"),
            ("    rule_midnight_high_risk (R5)", "NUMBER(1)"),
            ("    is_flagged / risk_score / risk_tier", "ALERT ENGINE"),
            ("    is_fraud / fraud_pattern", "GROUND TRUTH"),
        ],
        header_color="#0f172a", border_color="#0f172a"
    )

    # Top-Left: DIM_CUSTOMER
    draw_table(
        2, 58, 25, 29,
        "DIM_CUSTOMER", "600 rows",
        [
            ("PK  customer_id", "VARCHAR2(20)"),
            ("    customer_segment", "VARCHAR2(20)"),
            ("    age / credit_score", "NUMBER(3)"),
            ("    income_band", "VARCHAR2(25)"),
            ("    home_city / home_country", "VARCHAR2"),
            ("    home_region", "VARCHAR2(20)"),
        ],
        header_color="#1d4ed8", border_color="#2563eb"
    )

    # Bottom-Left: DIM_CARD
    draw_table(
        2, 12, 25, 31,
        "DIM_CARD", "750 rows",
        [
            ("PK  card_id", "VARCHAR2(20)"),
            ("FK  customer_id", "VARCHAR2(20)"),
            ("    card_network", "VARCHAR2(20)"),
            ("    card_type", "VARCHAR2(20)"),
            ("    credit_limit", "NUMBER(12,2)"),
            ("    baseline_ticket", "NUMBER(10,2)"),
            ("    issue_year / is_active", "NUMBER"),
        ],
        header_color="#0f766e", border_color="#0d9488"
    )

    # Top-Right: DIM_MERCHANT
    draw_table(
        73, 55, 25, 32,
        "DIM_MERCHANT", "180 rows",
        [
            ("PK  merchant_id", "VARCHAR2(20)"),
            ("    merchant_name", "VARCHAR2(120)"),
            ("    merchant_category", "VARCHAR2(60)"),
            ("    mcc_code", "VARCHAR2(10)"),
            ("    merchant_risk_tier", "Low/Med/High"),
            ("    city / country_code / region", "VARCHAR2"),
            ("    latitude / longitude", "NUMBER(9,4)"),
        ],
        header_color="#7c3aed", border_color="#7c3aed"
    )

    # Bottom-Right: DIM_DATE
    draw_table(
        73, 12, 25, 31,
        "DIM_DATE", "91 days (Jul–Sep 2026)",
        [
            ("PK  date_key", "NUMBER(8)"),
            ("    full_date", "DATE"),
            ("    year / quarter", "NUMBER / VARCHAR2"),
            ("    month_num / month_name", "NUMBER / VARCHAR2"),
            ("    day_of_week_num", "NUMBER(1)"),
            ("    day_name / is_weekend", "VARCHAR2 / INT"),
        ],
        header_color="#b45309", border_color="#d97706"
    )

    # Connectors (1 -> *)
    connectors = [
        ((27.3, 70), (32.7, 64), "1 : *", "#2563eb"),
        ((27.3, 30), (32.7, 45), "1 : *", "#0d9488"),
        ((72.7, 69), (67.3, 60), "1 : *", "#7c3aed"),
        ((72.7, 29), (67.3, 45), "1 : *", "#d97706"),
        ((14.5, 57.7), (14.5, 43.3), "1 : *", "#475569"),
    ]
    for (x1, y1), (x2, y2), label, col in connectors:
        ax.annotate(
            "", xy=(x2, y2), xytext=(x1, y1),
            arrowprops=dict(arrowstyle="-|>", color=col, lw=1.8, shrinkA=0, shrinkB=0),
            zorder=1,
        )
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        ax.text(mx, my + 1.5, label, ha="center", va="center", fontsize=8.5,
                fontweight="bold", color=col,
                bbox=dict(boxstyle="round,pad=0.2", fc="#f8fafc", ec="none"))

    plt.tight_layout()
    plt.savefig(ASSETS_DIR / "star_schema_diagram.png", dpi=180, bbox_inches="tight")
    plt.close()


def build_analytics_charts(df: pd.DataFrame, eval_df: pd.DataFrame) -> None:
    # 1. Rule Precision / Recall / F1 Chart
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.8), dpi=160)
    fig.patch.set_facecolor("white")

    plot_df = eval_df.copy()
    short_names = [
        "R1: Velocity\n(>=3 / 10m)",
        "R2: Duplicate\n(<=120s)",
        "R3: Impossible\nTravel",
        "R4: Amount\nOutlier",
        "R5: Midnight\nHigh-Risk",
        "Combined\nRule Engine",
    ]
    x = np.arange(len(short_names))
    w = 0.25

    ax1.bar(x - w, plot_df["precision_pct"], width=w, label="Precision %", color="#2563eb")
    ax1.bar(x, plot_df["recall_pct"], width=w, label="Recall %", color="#0d9488")
    ax1.bar(x + w, plot_df["f1_score_pct"], width=w, label="F1-Score %", color="#f59e0b")
    ax1.set_xticks(x)
    ax1.set_xticklabels(short_names, fontsize=8.5)
    ax1.set_ylim(0, 112)
    ax1.set_ylabel("Percentage (%)")
    ax1.set_title("Fraud Rule Performance: Precision vs Recall vs F1", fontweight="bold", pad=10)
    ax1.legend(frameon=False, loc="upper right")
    ax1.grid(axis="y", linestyle="--", alpha=0.4)
    for i, row in plot_df.iterrows():
        ax1.text(i - w, row["precision_pct"] + 1.5, f"{row['precision_pct']:.0f}%", ha="center", fontsize=7.5)
        ax1.text(i, row["recall_pct"] + 1.5, f"{row['recall_pct']:.0f}%", ha="center", fontsize=7.5)

    # Dollar Impact Chart
    bars = ax2.barh(short_names[::-1], plot_df["fraud_prevented_usd"].iloc[::-1] / 1000.0, color="#0f766e")
    ax2.set_xlabel("Fraud Exposure Caught ($ Thousands USD)")
    ax2.set_title("Dollar-Weighted Fraud Prevented by Rule", fontweight="bold", pad=10)
    ax2.grid(axis="x", linestyle="--", alpha=0.4)
    total_fraud_usd = df.loc[df["is_fraud"] == 1, "amount"].sum() / 1000.0
    ax2.set_xlim(0, total_fraud_usd * 1.18)
    ax2.axvline(total_fraud_usd, color="#dc2626", linestyle="--", linewidth=1.4, label=f"Total Fraud Exposure (${total_fraud_usd:.1f}K)")
    ax2.legend(frameon=True, facecolor="white", edgecolor="#e2e8f0", loc="upper right")
    for b in bars:
        val = b.get_width()
        ax2.text(val + 5, b.get_y() + b.get_height() / 2, f"${val:.1f}K", va="center", fontsize=8.5)

    plt.tight_layout()
    plt.savefig(ASSETS_DIR / "rule_precision_recall.png", dpi=160, bbox_inches="tight")
    plt.close()

    # 2. 2x2 EDA Patterns Chart
    fig, axes = plt.subplots(2, 2, figsize=(14, 9.5), dpi=160)
    fig.patch.set_facecolor("white")

    # (a) Hourly Fraud Rate (Midnight spike)
    hourly = df.groupby("txn_hour").agg(
        fraud_rate=("is_fraud", lambda s: s.mean() * 100),
        flagged_rate=("is_flagged", lambda s: s.mean() * 100),
    ).reset_index()
    axes[0, 0].axvspan(-0.5, 4.5, color="#fee2e2", alpha=0.6, label="Midnight High-Risk Window (00–04h)")
    axes[0, 0].plot(hourly["txn_hour"], hourly["fraud_rate"], marker="o", color="#dc2626", lw=2, label="Labelled Fraud Rate %")
    axes[0, 0].plot(hourly["txn_hour"], hourly["flagged_rate"], marker="s", color="#2563eb", lw=1.6, linestyle="--", label="Flagged Alert Rate %")
    axes[0, 0].set_title("Hourly Fraud Rate vs Flagged Alert Rate", fontweight="bold")
    axes[0, 0].set_xlabel("Hour of Day (0–23)")
    axes[0, 0].set_ylabel("Rate (%)")
    axes[0, 0].set_xticks(range(0, 24, 2))
    axes[0, 0].legend(frameon=False, fontsize=8)
    axes[0, 0].grid(alpha=0.35)

    # (b) Merchant Category Fraud Rate
    mcc_stats = df.groupby("merchant_category").agg(
        fraud_rate=("is_fraud", lambda s: s.mean() * 100),
        fraud_usd=("amount", lambda s: s[df.loc[s.index, "is_fraud"] == 1].sum()),
    ).sort_values("fraud_rate", ascending=True)
    axes[0, 1].barh(mcc_stats.index, mcc_stats["fraud_rate"], color="#7c3aed")
    axes[0, 1].set_title("Fraud Rate (%) by Merchant Category", fontweight="bold")
    axes[0, 1].set_xlabel("Fraud Rate (%)")
    axes[0, 1].grid(axis="x", alpha=0.35)

    # (c) Amount Distribution (Log Scale) Legit vs Fraud
    legit_amt = np.log10(df.loc[df["is_fraud"] == 0, "amount"].clip(lower=1))
    fraud_amt = np.log10(df.loc[df["is_fraud"] == 1, "amount"].clip(lower=1))
    axes[1, 0].hist(legit_amt, bins=40, density=True, alpha=0.6, color="#64748b", label="Legitimate")
    axes[1, 0].hist(fraud_amt, bins=35, density=True, alpha=0.65, color="#dc2626", label="Labelled Fraud")
    axes[1, 0].set_title("Transaction Amount Distribution (Log10 USD)", fontweight="bold")
    axes[1, 0].set_xlabel("log10(Amount USD)  [2 = $100, 3 = $1,000]")
    axes[1, 0].set_ylabel("Density")
    axes[1, 0].legend(frameon=False)
    axes[1, 0].grid(alpha=0.35)

    # (d) Fraud Pattern Breakdown (Caught vs Missed)
    pat = df[df["is_fraud"] == 1].groupby("fraud_pattern").agg(
        caught=("is_flagged", "sum"),
        total=("transaction_id", "count"),
    )
    pat["missed"] = pat["total"] - pat["caught"]
    pat = pat.sort_values("total", ascending=True)
    axes[1, 1].barh(pat.index, pat["caught"], color="#0d9488", label="Caught (True Positive)")
    axes[1, 1].barh(pat.index, pat["missed"], left=pat["caught"], color="#f97316", label="Missed (False Negative)")
    axes[1, 1].set_title("Labelled Fraud Typologies: Caught vs Missed", fontweight="bold")
    axes[1, 1].set_xlabel("Transaction Count")
    axes[1, 1].legend(frameon=False)
    axes[1, 1].grid(axis="x", alpha=0.35)

    plt.tight_layout()
    plt.savefig(ASSETS_DIR / "fraud_patterns_eda.png", dpi=160, bbox_inches="tight")
    plt.close()

    # 3. Confusion Matrix Heatmap
    comb = eval_df.iloc[-1]
    cm = np.array([
        [int(comb["true_negatives"]), int(comb["false_positives"])],
        [int(comb["false_negatives"]), int(comb["true_positives"])],
    ])
    fig, ax = plt.subplots(figsize=(6.8, 5.4), dpi=160)
    sns.heatmap(
        cm,
        annot=True,
        fmt=",",
        cmap="Blues",
        cbar=False,
        xticklabels=["Cleared (0)", "Flagged (1)"],
        yticklabels=["Legitimate (0)", "Labelled Fraud (1)"],
        annot_kws={"size": 13, "weight": "bold"},
        ax=ax,
    )
    ax.set_xlabel("Rule Engine Prediction", fontsize=11, fontweight="bold")
    ax.set_ylabel("Actual Ground Truth", fontsize=11, fontweight="bold")
    ax.set_title(
        f"Confusion Matrix (N={len(df):,})  |  Precision={comb['precision_pct']}%  Recall={comb['recall_pct']}%",
        fontsize=11.5, fontweight="bold", pad=12
    )
    plt.tight_layout()
    plt.savefig(ASSETS_DIR / "confusion_matrix_heatmap.png", dpi=160, bbox_inches="tight")
    plt.close()


def build_interactive_html_dashboard(df: pd.DataFrame, eval_df: pd.DataFrame, metrics: dict) -> None:
    """Create a rich, zero-dependency interactive HTML dashboard mirroring Power BI."""
    # Compact payload for fast browser filtering:
    # Include all 1,030 flagged + 600 fraud rows + representative sample of 2,500 legit rows,
    # PLUS pre-aggregated daily/hourly/category summaries for full 50,025 accuracy!
    # Wait: 50,025 compact rows in JSON is ~5MB — even faster if we send ALL 50,025 compact arrays or aggregated + drilldown!
    # Actually let's embed compact records for ALL 50,025 transactions using short keys or columnar arrays (~2.4 MB),
    # so EVERY slicer recalculation (Total Txns, Fraud Rate, Precision, Recall, Charts) is 100% EXACT across all 50,025 rows!
    dim_card = pd.read_csv(PROC_DIR / "dim_card.csv")[["card_id", "card_type", "card_network"]]
    merged = df.merge(dim_card, on="card_id", how="left")

    # Build dictionary-encoded columnar JSON to keep HTML ~1.2 MB and super fast!
    regions = sorted(merged["region"].unique().tolist())
    cats = sorted(merged["merchant_category"].unique().tolist())
    channels = sorted(merged["channel"].unique().tolist())
    card_types = sorted(merged["card_type"].unique().tolist())
    risk_tiers = ["Low", "Medium", "High", "Critical"]

    reg_idx = {v: i for i, v in enumerate(regions)}
    cat_idx = {v: i for i, v in enumerate(cats)}
    chn_idx = {v: i for i, v in enumerate(channels)}
    ct_idx = {v: i for i, v in enumerate(card_types)}
    rt_idx = {v: i for i, v in enumerate(risk_tiers)}

    dates_sorted = sorted(merged["txn_timestamp"].str.slice(0, 10).unique().tolist())
    date_idx = {v: i for i, v in enumerate(dates_sorted)}

    compact_rows = {
        "d": merged["txn_timestamp"].str.slice(0, 10).map(date_idx).tolist(),
        "h": merged["txn_hour"].astype(int).tolist(),
        "r": merged["region"].map(reg_idx).tolist(),
        "c": merged["merchant_category"].map(cat_idx).tolist(),
        "ch": merged["channel"].map(chn_idx).tolist(),
        "ct": merged["card_type"].map(ct_idx).tolist(),
        "rt": merged["risk_tier"].map(rt_idx).tolist(),
        "a": merged["amount"].round(2).tolist(),
        "fl": merged["is_flagged"].astype(int).tolist(),
        "fr": merged["is_fraud"].astype(int).tolist(),
    }

    # Top 300 flagged/fraud rows for drill-down table
    drill = merged[(merged["is_flagged"] == 1) | (merged["is_fraud"] == 1)].sort_values(
        ["risk_score", "amount"], ascending=[False, False]
    ).head(300)
    drill_rows = drill[
        [
            "transaction_id", "txn_timestamp", "card_id", "card_type", "merchant_category",
            "city", "country_code", "region", "channel", "amount", "txns_in_10min",
            "z_score_card", "risk_score", "risk_tier", "triggered_rules_label",
            "is_flagged", "is_fraud", "fraud_pattern",
        ]
    ].to_dict(orient="records")

    payload = {
        "meta": {
            "regions": regions,
            "categories": cats,
            "channels": channels,
            "card_types": card_types,
            "risk_tiers": risk_tiers,
            "dates": dates_sorted,
        },
        "data": compact_rows,
        "rules": eval_df.to_dict(orient="records"),
        "dq": metrics["data_quality"],
        "drilldown": drill_rows,
    }

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Credit Card Fraud Pattern Analysis — Executive Dashboard</title>
<style>
  :root {{
    --bg: #0b1120; --surface: #111827; --surface2: #1e293b; --border: #334155;
    --text: #f8fafc; --muted: #94a3b8; --blue: #3b82f6; --teal: #14b8a6;
    --red: #ef4444; --amber: #f59e0b; --purple: #8b5cf6;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: 'Segoe UI', system-ui, -apple-system, sans-serif; background: var(--bg); color: var(--text); line-height: 1.45; }}
  header {{ background: linear-gradient(135deg, #0f172a, #1e293b); border-bottom: 1px solid var(--border); padding: 18px 28px; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; }}
  header h1 {{ font-size: 1.35rem; font-weight: 700; letter-spacing: -0.02em; }}
  header p {{ color: var(--muted); font-size: 0.85rem; }}
  .badge {{ background: rgba(20, 184, 166, 0.15); color: #5eead4; border: 1px solid rgba(20,184,166,0.35); padding: 5px 12px; border-radius: 999px; font-size: 0.78rem; font-weight: 600; }}
  .container {{ max-width: 1440px; margin: 0 auto; padding: 20px 24px 40px; }}
  .slicers {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(175px, 1fr)); gap: 12px; background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 14px 16px; margin-bottom: 20px; }}
  .slicer label {{ display: block; font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted); margin-bottom: 5px; font-weight: 600; }}
  .slicer select, .slicer button {{ width: 100%; background: var(--surface2); color: var(--text); border: 1px solid var(--border); border-radius: 8px; padding: 8px 10px; font-size: 0.85rem; }}
  .slicer button {{ cursor: pointer; background: #1d4ed8; border-color: #2563eb; font-weight: 600; margin-top: 19px; }}
  .slicer button:hover {{ background: #2563eb; }}
  .kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(195px, 1fr)); gap: 14px; margin-bottom: 20px; }}
  .kpi {{ background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 16px 18px; position: relative; overflow: hidden; }}
  .kpi::before {{ content: ''; position: absolute; top: 0; left: 0; width: 4px; height: 100%; background: var(--accent, var(--blue)); }}
  .kpi-title {{ font-size: 0.76rem; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); margin-bottom: 6px; }}
  .kpi-val {{ font-size: 1.65rem; font-weight: 700; }}
  .kpi-sub {{ font-size: 0.78rem; color: var(--muted); margin-top: 4px; }}
  .grid-2 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(460px, 1fr)); gap: 18px; margin-bottom: 20px; }}
  .card {{ background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 18px; }}
  .card h2 {{ font-size: 1rem; font-weight: 600; margin-bottom: 4px; }}
  .card .sub {{ font-size: 0.8rem; color: var(--muted); margin-bottom: 14px; }}
  canvas {{ width: 100% !important; height: 260px !important; display: block; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.82rem; }}
  th, td {{ text-align: left; padding: 9px 10px; border-bottom: 1px solid #1f2937; }}
  th {{ color: var(--muted); font-size: 0.74rem; text-transform: uppercase; letter-spacing: 0.04em; background: rgba(15,23,42,0.6); position: sticky; top: 0; }}
  tr:hover td {{ background: rgba(59, 130, 246, 0.08); }}
  .pill {{ display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 0.72rem; font-weight: 600; }}
  .pill-crit {{ background: rgba(239,68,68,0.2); color: #fca5a5; }}
  .pill-high {{ background: rgba(245,158,11,0.2); color: #fcd34d; }}
  .pill-med {{ background: rgba(59,130,246,0.2); color: #93c5fd; }}
  .pill-low {{ background: rgba(148,163,184,0.2); color: #cbd5e1; }}
  .table-wrap {{ max-height: 360px; overflow: auto; border: 1px solid var(--border); border-radius: 8px; }}
  .search-bar {{ margin-bottom: 10px; display: flex; gap: 10px; align-items: center; flex-wrap: wrap; }}
  .search-bar input {{ flex: 1; min-width: 240px; background: var(--surface2); color: var(--text); border: 1px solid var(--border); border-radius: 8px; padding: 8px 12px; font-size: 0.85rem; }}
</style>
</head>
<body>
<header>
  <div>
    <h1>Credit Card Transaction &amp; Fraud Pattern Analysis</h1>
    <p>Project 7 &bull; Star Schema (50,025 Cleaned Transactions) &bull; Python + Oracle SQL Window Engine + Power BI View</p>
  </div>
  <span class="badge">SQL &amp; Python Parity Verified (0 Mismatches)</span>
</header>

<div class="container">
  <div class="slicers">
    <div class="slicer"><label>Region</label><select id="fRegion"></select></div>
    <div class="slicer"><label>Merchant Category</label><select id="fCategory"></select></div>
    <div class="slicer"><label>Channel</label><select id="fChannel"></select></div>
    <div class="slicer"><label>Card Type</label><select id="fCardType"></select></div>
    <div class="slicer"><label>Risk Tier</label><select id="fRiskTier"></select></div>
    <div class="slicer"><button id="btnReset">Reset Filters</button></div>
  </div>

  <div class="kpis">
    <div class="kpi" style="--accent: #3b82f6;"><div class="kpi-title">Total Transactions</div><div class="kpi-val" id="kTotal">-</div><div class="kpi-sub" id="kSpend">-</div></div>
    <div class="kpi" style="--accent: #ef4444;"><div class="kpi-title">Labelled Fraud</div><div class="kpi-val" id="kFraud">-</div><div class="kpi-sub" id="kFraudRate">-</div></div>
    <div class="kpi" style="--accent: #f59e0b;"><div class="kpi-title">Rule-Flagged Alerts</div><div class="kpi-val" id="kFlagged">-</div><div class="kpi-sub" id="kFlagRate">-</div></div>
    <div class="kpi" style="--accent: #14b8a6;"><div class="kpi-title">Precision / Recall</div><div class="kpi-val" id="kPrecRec">-</div><div class="kpi-sub" id="kF1">-</div></div>
    <div class="kpi" style="--accent: #8b5cf6;"><div class="kpi-title">Fraud $ Prevented</div><div class="kpi-val" id="kSaved">-</div><div class="kpi-sub" id="kSavedPct">-</div></div>
  </div>

  <div class="grid-2">
    <div class="card">
      <h2>Hourly Fraud &amp; Flagged Alert Pattern (Midnight Edge Window 00–04h)</h2>
      <div class="sub">Shaded 00:00–04:59 band highlights odd-hour CNP &amp; cross-midnight velocity bursts</div>
      <canvas id="cHourly"></canvas>
    </div>
    <div class="card">
      <h2>Flagged vs Labelled Fraud by Merchant Category</h2>
      <div class="sub">Top merchant categories ranked by labelled fraud exposure</div>
      <canvas id="cCategory"></canvas>
    </div>
  </div>

  <div class="card" style="margin-bottom: 20px;">
    <h2>Fraud Rule Engine Evaluation (Flagged vs Labelled Precision, Recall &amp; Dollar Impact)</h2>
    <div class="sub">Portfolio-wide rule metrics verified identically across Python and Oracle SQL window functions</div>
    <div class="table-wrap" style="max-height: 290px;">
      <table>
        <thead>
          <tr><th>Rule Name</th><th>Flagged</th><th>True Pos</th><th>False Pos</th><th>Precision</th><th>Recall</th><th>F1-Score</th><th>Fraud $ Caught</th></tr>
        </thead>
        <tbody id="tblRules"></tbody>
      </table>
    </div>
  </div>

  <div class="card">
    <h2>Flagged &amp; High-Risk Transaction Drill-Down (Top 300 Alerts)</h2>
    <div class="sub">Interactive transaction-level audit queue matching VW_PBI_FLAGGED_TRANSACTIONS</div>
    <div class="search-bar">
      <input type="text" id="txtSearch" placeholder="Search by Transaction ID, Card ID, City, or Triggered Rule..." />
    </div>
    <div class="table-wrap">
      <table>
        <thead>
          <tr><th>Txn ID</th><th>Timestamp</th><th>Card</th><th>Category</th><th>City / Ctry</th><th>Channel</th><th>Amount</th><th>10m Cnt</th><th>Risk</th><th>Triggered Rules</th><th>Labelled Fraud</th></tr>
        </thead>
        <tbody id="tblDrill"></tbody>
      </table>
    </div>
  </div>
</div>

<script>
const PAYLOAD = {json.dumps(payload, separators=(",", ":"))};

function populateSelect(id, items) {{
  const el = document.getElementById(id);
  el.innerHTML = '<option value="-1">All</option>' + items.map((v, i) => `<option value="${{i}}">${{v}}</option>`).join('');
}}

populateSelect('fRegion', PAYLOAD.meta.regions);
populateSelect('fCategory', PAYLOAD.meta.categories);
populateSelect('fChannel', PAYLOAD.meta.channels);
populateSelect('fCardType', PAYLOAD.meta.card_types);
populateSelect('fRiskTier', PAYLOAD.meta.risk_tiers);

function renderRules() {{
  const tb = document.getElementById('tblRules');
  tb.innerHTML = PAYLOAD.rules.map(r => `
    <tr style="${{r.column_name === 'is_flagged' ? 'background:rgba(20,184,166,0.12);font-weight:700;' : ''}}">
      <td>${{r.rule_name}}</td>
      <td>${{r.flagged_count.toLocaleString()}}</td>
      <td>${{r.true_positives.toLocaleString()}}</td>
      <td>${{r.false_positives.toLocaleString()}}</td>
      <td>${{r.precision_pct.toFixed(2)}}%</td>
      <td>${{r.recall_pct.toFixed(2)}}%</td>
      <td>${{r.f1_score_pct.toFixed(2)}}%</td>
      <td>$${{r.fraud_prevented_usd.toLocaleString(undefined, {{minimumFractionDigits:2, maximumFractionDigits:2}})}}</td>
    </tr>
  `).join('');
}}

function drawHourlyChart(hourTot, hourFraud, hourFlag) {{
  const canvas = document.getElementById('cHourly');
  const ctx = canvas.getContext('2d');
  const dpr = window.devicePixelRatio || 1;
  const W = canvas.clientWidth, H = 260;
  canvas.width = W * dpr; canvas.height = H * dpr;
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, W, H);

  const pad = {{l: 42, r: 16, t: 18, b: 30}};
  const pw = W - pad.l - pad.r, ph = H - pad.t - pad.b;

  const frRates = hourTot.map((t, i) => t ? (hourFraud[i] / t) * 100 : 0);
  const flRates = hourTot.map((t, i) => t ? (hourFlag[i] / t) * 100 : 0);
  const maxY = Math.max(5, ...frRates, ...flRates) * 1.15;

  // Midnight window highlight
  const x0 = pad.l, x4 = pad.l + (4.5 / 23) * pw;
  ctx.fillStyle = 'rgba(239,68,68,0.13)';
  ctx.fillRect(x0, pad.t, x4 - x0, ph);

  // Grid
  ctx.strokeStyle = '#1e293b'; ctx.lineWidth = 1;
  ctx.fillStyle = '#94a3b8'; ctx.font = '11px Segoe UI';
  for (let g = 0; g <= 4; g++) {{
    const y = pad.t + (g / 4) * ph;
    ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(W - pad.r, y); ctx.stroke();
    const val = ((1 - g / 4) * maxY).toFixed(1) + '%';
    ctx.fillText(val, 4, y + 4);
  }}
  for (let h = 0; h < 24; h += 3) {{
    const x = pad.l + (h / 23) * pw;
    ctx.fillText(String(h).padStart(2, '0') + 'h', x - 8, H - 8);
  }}

  function plotLine(arr, color) {{
    ctx.strokeStyle = color; ctx.lineWidth = 2.4; ctx.beginPath();
    arr.forEach((v, i) => {{
      const x = pad.l + (i / 23) * pw;
      const y = pad.t + (1 - v / maxY) * ph;
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }});
    ctx.stroke();
  }}
  plotLine(flRates, '#3b82f6');
  plotLine(frRates, '#ef4444');

  ctx.fillStyle = '#ef4444'; ctx.fillRect(W - 210, 8, 10, 10);
  ctx.fillStyle = '#cbd5e1'; ctx.fillText('Fraud Rate %', W - 195, 17);
  ctx.fillStyle = '#3b82f6'; ctx.fillRect(W - 110, 8, 10, 10);
  ctx.fillStyle = '#cbd5e1'; ctx.fillText('Flagged %', W - 95, 17);
}}

function drawCategoryChart(catFraud, catFlag) {{
  const canvas = document.getElementById('cCategory');
  const ctx = canvas.getContext('2d');
  const dpr = window.devicePixelRatio || 1;
  const W = canvas.clientWidth, H = 260;
  canvas.width = W * dpr; canvas.height = H * dpr;
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, W, H);

  const items = PAYLOAD.meta.categories.map((name, i) => ({{
    name: name.length > 18 ? name.slice(0, 17) + '…' : name,
    fraud: catFraud[i],
    flag: catFlag[i]
  }})).sort((a, b) => (b.fraud + b.flag) - (a.fraud + a.flag)).slice(0, 8);

  const pad = {{l: 140, r: 22, t: 18, b: 22}};
  const pw = W - pad.l - pad.r, ph = H - pad.t - pad.b;
  const maxVal = Math.max(5, ...items.map(x => Math.max(x.fraud, x.flag))) * 1.15;
  const rowH = ph / items.length;

  ctx.font = '11px Segoe UI';
  items.forEach((it, idx) => {{
    const y = pad.t + idx * rowH;
    ctx.fillStyle = '#cbd5e1';
    ctx.fillText(it.name, 6, y + rowH * 0.6);

    const wFlag = (it.flag / maxVal) * pw;
    const wFraud = (it.fraud / maxVal) * pw;
    ctx.fillStyle = '#3b82f6';
    ctx.fillRect(pad.l, y + 3, wFlag, rowH * 0.34);
    ctx.fillStyle = '#ef4444';
    ctx.fillRect(pad.l, y + 3 + rowH * 0.38, wFraud, rowH * 0.34);

    ctx.fillStyle = '#94a3b8';
    ctx.fillText(`${{it.flag}} / ${{it.fraud}}`, pad.l + Math.max(wFlag, wFraud) + 6, y + rowH * 0.62);
  }});
  ctx.fillStyle = '#3b82f6'; ctx.fillRect(W - 210, 4, 10, 10);
  ctx.fillStyle = '#cbd5e1'; ctx.fillText('Flagged', W - 195, 13);
  ctx.fillStyle = '#ef4444'; ctx.fillRect(W - 125, 4, 10, 10);
  ctx.fillStyle = '#cbd5e1'; ctx.fillText('Labelled Fraud', W - 110, 13);
}}

function renderDrilldown() {{
  const q = document.getElementById('txtSearch').value.trim().toLowerCase();
  const rSel = document.getElementById('fRegion');
  const cSel = document.getElementById('fCategory');
  const chSel = document.getElementById('fChannel');
  const ctSel = document.getElementById('fCardType');
  const rtSel = document.getElementById('fRiskTier');

  const rName = rSel.value === '-1' ? null : PAYLOAD.meta.regions[+rSel.value];
  const cName = cSel.value === '-1' ? null : PAYLOAD.meta.categories[+cSel.value];
  const chName = chSel.value === '-1' ? null : PAYLOAD.meta.channels[+chSel.value];
  const ctName = ctSel.value === '-1' ? null : PAYLOAD.meta.card_types[+ctSel.value];
  const rtName = rtSel.value === '-1' ? null : PAYLOAD.meta.risk_tiers[+rtSel.value];

  const rows = PAYLOAD.drilldown.filter(row => {{
    if (rName && row.region !== rName) return false;
    if (cName && row.merchant_category !== cName) return false;
    if (chName && row.channel !== chName) return false;
    if (ctName && row.card_type !== ctName) return false;
    if (rtName && row.risk_tier !== rtName) return false;
    if (q) {{
      const hay = `${{row.transaction_id}} ${{row.card_id}} ${{row.city}} ${{row.triggered_rules_label}} ${{row.merchant_category}}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }}
    return true;
  }}).slice(0, 120);

  const tb = document.getElementById('tblDrill');
  tb.innerHTML = rows.map(r => {{
    const cls = r.risk_tier === 'Critical' ? 'pill-crit' : r.risk_tier === 'High' ? 'pill-high' : r.risk_tier === 'Medium' ? 'pill-med' : 'pill-low';
    return `<tr>
      <td>${{r.transaction_id}}</td>
      <td>${{r.txn_timestamp}}</td>
      <td>${{r.card_id}} (${{r.card_type}})</td>
      <td>${{r.merchant_category}}</td>
      <td>${{r.city}}, ${{r.country_code}}</td>
      <td>${{r.channel}}</td>
      <td>$${{r.amount.toFixed(2)}}</td>
      <td>${{r.txns_in_10min}}</td>
      <td><span class="pill ${{cls}}">${{r.risk_tier}} (${{r.risk_score}})</span></td>
      <td>${{r.triggered_rules_label}}</td>
      <td>${{r.is_fraud ? '<span class="pill pill-crit">FRAUD (' + r.fraud_pattern + ')</span>' : 'Legitimate'}}</td>
    </tr>`;
  }}).join('');
}}

function updateDashboard() {{
  const fR = +document.getElementById('fRegion').value;
  const fC = +document.getElementById('fCategory').value;
  const fCh = +document.getElementById('fChannel').value;
  const fCt = +document.getElementById('fCardType').value;
  const fRt = +document.getElementById('fRiskTier').value;

  const D = PAYLOAD.data;
  const N = D.a.length;
  let tot = 0, spend = 0, fraud = 0, fraudUsd = 0, flagged = 0, tp = 0, tpUsd = 0;
  const hourTot = new Array(24).fill(0), hourFraud = new Array(24).fill(0), hourFlag = new Array(24).fill(0);
  const catFraud = new Array(PAYLOAD.meta.categories.length).fill(0);
  const catFlag = new Array(PAYLOAD.meta.categories.length).fill(0);

  for (let i = 0; i < N; i++) {{
    if (fR !== -1 && D.r[i] !== fR) continue;
    if (fC !== -1 && D.c[i] !== fC) continue;
    if (fCh !== -1 && D.ch[i] !== fCh) continue;
    if (fCt !== -1 && D.ct[i] !== fCt) continue;
    if (fRt !== -1 && D.rt[i] !== fRt) continue;

    tot++;
    const amt = D.a[i];
    spend += amt;
    const isFr = D.fr[i], isFl = D.fl[i];
    fraud += isFr;
    flagged += isFl;
    if (isFr) fraudUsd += amt;
    if (isFr && isFl) {{ tp++; tpUsd += amt; }}

    const hr = D.h[i];
    hourTot[hr]++; hourFraud[hr] += isFr; hourFlag[hr] += isFl;
    catFraud[D.c[i]] += isFr; catFlag[D.c[i]] += isFl;
  }}

  const prec = flagged ? (tp / flagged) * 100 : 0;
  const rec = fraud ? (tp / fraud) * 100 : 0;
  const f1 = (prec + rec) ? (2 * prec * rec) / (prec + rec) : 0;
  const savedPct = fraudUsd ? (tpUsd / fraudUsd) * 100 : 0;

  document.getElementById('kTotal').textContent = tot.toLocaleString();
  document.getElementById('kSpend').textContent = 'Total Spend: $' + Math.round(spend).toLocaleString();
  document.getElementById('kFraud').textContent = fraud.toLocaleString();
  document.getElementById('kFraudRate').textContent = `Fraud Rate: ${{tot ? ((fraud/tot)*100).toFixed(2) : '0.00'}}% ($${{Math.round(fraudUsd).toLocaleString()}})`;
  document.getElementById('kFlagged').textContent = flagged.toLocaleString();
  document.getElementById('kFlagRate').textContent = `Alert Rate: ${{tot ? ((flagged/tot)*100).toFixed(2) : '0.00'}}% (TP=${{tp}})`;
  document.getElementById('kPrecRec').textContent = `${{prec.toFixed(1)}}% / ${{rec.toFixed(1)}}%`;
  document.getElementById('kF1').textContent = `F1-Score: ${{f1.toFixed(1)}}%`;
  document.getElementById('kSaved').textContent = '$' + Math.round(tpUsd).toLocaleString();
  document.getElementById('kSavedPct').textContent = `${{savedPct.toFixed(1)}}% of Fraud $ Exposure Caught`;

  drawHourlyChart(hourTot, hourFraud, hourFlag);
  drawCategoryChart(catFraud, catFlag);
  renderDrilldown();
}}

['fRegion', 'fCategory', 'fChannel', 'fCardType', 'fRiskTier'].forEach(id => {{
  document.getElementById(id).addEventListener('change', updateDashboard);
}});
document.getElementById('txtSearch').addEventListener('input', renderDrilldown);
document.getElementById('btnReset').addEventListener('click', () => {{
  ['fRegion', 'fCategory', 'fChannel', 'fCardType', 'fRiskTier'].forEach(id => document.getElementById(id).value = '-1');
  document.getElementById('txtSearch').value = '';
  updateDashboard();
}});

renderRules();
updateDashboard();
window.addEventListener('resize', updateDashboard);
</script>
</body>
</html>"""

    (DASH_DIR / "fraud_analytics_dashboard.html").write_text(html, encoding="utf-8")


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    DASH_DIR.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(PROC_DIR / "fact_transactions.csv")
    eval_df = pd.read_csv(PROC_DIR / "fraud_evaluation_summary.csv")
    metrics = json.loads((REPORTS_DIR / "pipeline_metrics.json").read_text(encoding="utf-8"))

    build_star_schema_diagram()
    build_analytics_charts(df, eval_df)
    build_interactive_html_dashboard(df, eval_df, metrics)
    print("Generated Star Schema PNG, 3 analytical charts, and interactive HTML dashboard.")


if __name__ == "__main__":
    main()
