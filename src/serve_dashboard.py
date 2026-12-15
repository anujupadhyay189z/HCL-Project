"""
Full-Featured Web Server for the Credit Card Transaction & Fraud Analytics Portal.

Serves:
  - Multi-route web portal (/, /alerts, /rules, /data-quality, /settings, /about)
  - Static assets (/assets/*, /docs-assets/*)
  - Live JSON APIs:
      GET  /api/bootstrap      -> Portfolio data, metrics, SQL verification, quarantine, drilldown
      POST /api/simulate       -> Real-time Python 5-rule & Z-score transaction simulator
      GET  /api/export-alerts  -> Downloadable CSV of flagged transactions
"""

from __future__ import annotations

import functools
import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict
from urllib.parse import urlparse

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
DASH_DIR = BASE_DIR / "dashboard"
PROC_DIR = BASE_DIR / "data" / "processed"
REPORTS_DIR = BASE_DIR / "reports"
DOCS_ASSETS_DIR = BASE_DIR / "docs" / "assets"
SQL_ORACLE_FILE = BASE_DIR / "sql" / "oracle" / "03_fraud_velocity_queries.sql"

HOST = "127.0.0.1"
PORT = 8050

HIGH_RISK_MCCS = {
    "Online Retail",
    "Electronics & Gadgets",
    "Travel & Airlines",
    "Digital Goods & Gaming",
    "Luxury & Jewelry",
}

PAGE_ROUTES = {"/", "/index.html", "/alerts", "/rules", "/data-quality", "/settings", "/about"}

_CACHE: Dict[str, Any] = {}


def build_bootstrap_payload() -> bytes:
    if "bootstrap_bytes" in _CACHE:
        return _CACHE["bootstrap_bytes"]

    fact = pd.read_csv(PROC_DIR / "fact_transactions.csv")
    dim_card = pd.read_csv(PROC_DIR / "dim_card.csv")[["card_id", "card_type", "card_network"]]
    eval_df = pd.read_csv(PROC_DIR / "fraud_evaluation_summary.csv")
    quarantine_df = pd.read_csv(PROC_DIR / "dq_quarantine.csv")
    metrics = json.loads((REPORTS_DIR / "pipeline_metrics.json").read_text(encoding="utf-8"))
    sql_ver = json.loads((REPORTS_DIR / "sql_verification.json").read_text(encoding="utf-8"))
    oracle_sql = SQL_ORACLE_FILE.read_text(encoding="utf-8")

    merged = fact.merge(dim_card, on="card_id", how="left")

    regions = sorted(merged["region"].unique().tolist())
    cats = sorted(merged["merchant_category"].unique().tolist())
    channels = sorted(merged["channel"].unique().tolist())
    card_types = sorted(merged["card_type"].unique().tolist())
    risk_tiers = ["Low", "Medium", "High", "Critical"]
    dates_sorted = sorted(merged["txn_timestamp"].str.slice(0, 10).unique().tolist())

    reg_idx = {v: i for i, v in enumerate(regions)}
    cat_idx = {v: i for i, v in enumerate(cats)}
    chn_idx = {v: i for i, v in enumerate(channels)}
    ct_idx = {v: i for i, v in enumerate(card_types)}
    rt_idx = {v: i for i, v in enumerate(risk_tiers)}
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

    # All flagged or labelled fraud rows (up to 600 top by risk_score & amount) for rich queue
    drill = (
        merged[(merged["is_flagged"] == 1) | (merged["is_fraud"] == 1)]
        .sort_values(["risk_score", "amount"], ascending=[False, False])
        .head(600)
    )
    drill_cols = [
        "transaction_id", "txn_timestamp", "card_id", "customer_id", "card_type", "card_network",
        "merchant_id", "merchant_category", "city", "country_code", "region", "channel",
        "is_card_present", "amount", "txns_in_10min", "spend_in_10min",
        "seconds_since_prev_txn", "distance_from_prev_km", "implied_speed_kmh",
        "z_score_card", "amount_to_card_median", "risk_score", "risk_tier",
        "triggered_rules_label", "is_flagged", "is_fraud", "fraud_pattern",
    ]
    drill_rows = drill[drill_cols].where(drill[drill_cols].notna(), None).to_dict(orient="records")

    q_cols = ["transaction_id", "card_id", "amount", "txn_timestamp", "quarantine_reason"]
    q_rows = quarantine_df[q_cols].fillna("").to_dict(orient="records")

    payload = {
        "meta": {
            "regions": regions,
            "categories": cats,
            "channels": channels,
            "card_types": card_types,
            "risk_tiers": risk_tiers,
            "dates": dates_sorted,
            "high_risk_mccs": sorted(HIGH_RISK_MCCS),
        },
        "data": compact_rows,
        "rules": eval_df.to_dict(orient="records"),
        "metrics": metrics,
        "sql_verification": sql_ver,
        "drilldown": drill_rows,
        "quarantine": q_rows,
        "oracle_sql_snippet": oracle_sql,
    }
    raw_bytes = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    _CACHE["bootstrap_bytes"] = raw_bytes
    return raw_bytes


def score_simulated_transaction(body: Dict[str, Any]) -> Dict[str, Any]:
    """Evaluate a simulated transaction through the exact 5-rule Python engine."""
    amount = max(float(body.get("amount", 100.0)), 0.01)
    txn_hour = int(body.get("txn_hour", 14)) % 24
    is_cp = 1 if int(body.get("is_card_present", 0)) == 1 else 0
    mcc = str(body.get("merchant_category", "Online Retail"))
    txns_10m = max(int(body.get("txns_in_10min", 1)), 1)
    sec_prev = max(int(body.get("seconds_since_prev_txn", 3600)), 1)
    same_merch_amt = bool(body.get("same_merchant_and_amount", False))
    diff_country = bool(body.get("diff_country_from_prev", False))
    prev_cp = 1 if int(body.get("prev_card_present", 1)) == 1 else 0
    dist_km = max(float(body.get("distance_from_prev_km", 0.0)), 0.0)
    card_avg = max(float(body.get("card_avg_amt", 75.0)), 1.0)
    card_std = max(float(body.get("card_std_amt", 40.0)), 15.0)
    card_med = max(float(body.get("card_median_amt", 60.0)), 1.0)

    implied_speed = round(dist_km / max(sec_prev / 3600.0, 1.0 / 3600.0), 1) if sec_prev <= 7200 else 0.0
    z_score = round((amount - card_avg) / card_std, 3)
    med_ratio = round(amount / card_med, 2)

    r1 = int(txns_10m >= 3)
    r2 = int(same_merch_amt and sec_prev <= 120)
    r3 = int(is_cp == 1 and prev_cp == 1 and sec_prev <= 3600 and (diff_country or dist_km > 500.0) and implied_speed > 800.0)
    r4 = int(amount >= 500.0 and (z_score >= 3.0 or med_ratio >= 5.0))
    r5 = int(0 <= txn_hour <= 4 and is_cp == 0 and amount >= 250.0 and mcc in HIGH_RISK_MCCS)

    triggered = []
    if r1:
        triggered.append("R1:Velocity_Burst")
    if r2:
        triggered.append("R2:Duplicate_Swipe")
    if r3:
        triggered.append("R3:Impossible_Travel")
    if r4:
        triggered.append("R4:Amount_Outlier")
    if r5:
        triggered.append("R5:Midnight_HighRisk")

    raw_score = r3 * 45 + r1 * 40 + r2 * 38 + r4 * 32 + r5 * 30 + min(max(z_score, 0.0), 5.0) * 4.0
    risk_score = round(min(max(raw_score, 0.0), 100.0), 1)
    if risk_score >= 70:
        tier = "Critical"
    elif risk_score >= 40:
        tier = "High"
    elif risk_score >= 15:
        tier = "Medium"
    else:
        tier = "Low"

    return {
        "is_flagged": int(len(triggered) >= 1),
        "risk_score": risk_score,
        "risk_tier": tier,
        "z_score_card": z_score,
        "amount_to_card_median": med_ratio,
        "implied_speed_kmh": implied_speed,
        "triggered_rules": triggered if triggered else ["None"],
        "rules_breakdown": {
            "R1_velocity_burst": r1,
            "R2_duplicate_swipe": r2,
            "R3_impossible_travel": r3,
            "R4_amount_outlier": r4,
            "R5_midnight_high_risk": r5,
        },
    }


class PortalHandler(BaseHTTPRequestHandler):
    def _send_bytes(self, status: int, content_type: str, data: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)

    def _serve_file(self, path: Path) -> None:
        if not path.exists() or not path.is_file():
            self._send_bytes(404, "text/plain; charset=utf-8", b"Not Found")
            return
        ctype, _ = mimetypes.guess_type(str(path))
        self._send_bytes(200, ctype or "application/octet-stream", path.read_bytes())

    def do_GET(self) -> None:
        parsed = urlparse(self.path).path

        if parsed in PAGE_ROUTES:
            self._serve_file(DASH_DIR / "index.html")
            return

        if parsed == "/api/bootstrap":
            self._send_bytes(200, "application/json; charset=utf-8", build_bootstrap_payload())
            return

        if parsed == "/api/export-alerts":
            fact = pd.read_csv(PROC_DIR / "fact_transactions.csv")
            flagged = fact[fact["is_flagged"] == 1].sort_values("risk_score", ascending=False)
            csv_bytes = flagged.to_csv(index=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="flagged_transactions_export.csv"')
            self.send_header("Content-Length", str(len(csv_bytes)))
            self.end_headers()
            self.wfile.write(csv_bytes)
            return

        if parsed.startswith("/assets/"):
            rel = parsed.removeprefix("/assets/").lstrip("/")
            self._serve_file((DASH_DIR / "assets" / rel).resolve())
            return

        if parsed.startswith("/docs-assets/"):
            rel = parsed.removeprefix("/docs-assets/").lstrip("/")
            self._serve_file((DOCS_ASSETS_DIR / rel).resolve())
            return

        if parsed == "/legacy":
            self._serve_file(DASH_DIR / "fraud_analytics_dashboard.html")
            return

        self._send_bytes(404, "text/plain; charset=utf-8", b"404 - Page Not Found")

    def do_POST(self) -> None:
        parsed = urlparse(self.path).path
        if parsed == "/api/simulate":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
            except json.JSONDecodeError:
                body = {}
            res = score_simulated_transaction(body)
            self._send_bytes(200, "application/json; charset=utf-8", json.dumps(res).encode("utf-8"))
            return
        self._send_bytes(404, "application/json; charset=utf-8", b'{"error":"Not Found"}')

    def log_message(self, format: str, *args: Any) -> None:
        # Clean concise server logs
        print(f"[FraudPortal] {self.address_string()} - {format % args}")


def main() -> None:
    # Warm cache before accepting requests
    build_bootstrap_payload()
    server = ThreadingHTTPServer((HOST, PORT), PortalHandler)
    print(f"Credit Card Fraud Analytics Portal running at http://localhost:{PORT}/")
    server.serve_forever()


if __name__ == "__main__":
    main()
