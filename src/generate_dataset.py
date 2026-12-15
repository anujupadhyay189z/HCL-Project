"""
Deterministic synthetic Credit Card Transaction Dataset Generator.

Generates realistic banking dimensions (customers, cards, merchants) and
~50,000+ transactions over 90 days with:
  - Severe class imbalance (~1.2% fraud rate)
  - 5 realistic fraud typologies (velocity bursts, duplicate swipes,
    impossible travel, high-value outliers, midnight high-risk CNP)
  - Explicit midnight-crossing velocity test sequences
  - Intentional raw data-quality defects (duplicate IDs, nulls, malformed dates,
    negative/zero amounts, whitespace/casing drift, orphan card IDs)
    so the ETL cleaning pipeline and DQ report verify real remediation.
"""

from __future__ import annotations

import math
from pathlib import Path
import numpy as np
import pandas as pd

SEED = 42
BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"

CITIES = [
    ("New York", "US", "Northeast", 40.7128, -74.0060),
    ("Boston", "US", "Northeast", 42.3601, -71.0589),
    ("Chicago", "US", "Midwest", 41.8781, -87.6298),
    ("Austin", "US", "South", 30.2672, -97.7431),
    ("Miami", "US", "South", 25.7617, -80.1918),
    ("San Francisco", "US", "West", 37.7749, -122.4194),
    ("Seattle", "US", "West", 47.6062, -122.3321),
    ("Denver", "US", "West", 39.7392, -104.9903),
]

INTL_CITIES = [
    ("London", "GB", "Europe", 51.5072, -0.1276),
    ("Frankfurt", "DE", "Europe", 50.1109, 8.6821),
    ("Singapore", "SG", "APAC", 1.3521, 103.8198),
    ("Dubai", "AE", "MENA", 25.2048, 55.2708),
    ("Sao Paulo", "BR", "LATAM", -23.5505, -46.6333),
    ("Lagos", "NG", "Africa", 6.5244, 3.3792),
]

MCC_CONFIG = [
    ("Grocery & Supermarkets", "5411", "Low", 48.0, 0.55),
    ("Dining & Cafes", "5812", "Low", 32.0, 0.60),
    ("Fuel & Gas", "5541", "Low", 44.0, 0.45),
    ("Utilities & Telecom", "4814", "Low", 85.0, 0.50),
    ("Healthcare & Pharmacy", "5912", "Low", 65.0, 0.65),
    ("Department Stores", "5311", "Medium", 95.0, 0.70),
    ("Online Retail", "5999", "High", 110.0, 0.80),
    ("Electronics & Gadgets", "5732", "High", 240.0, 0.75),
    ("Travel & Airlines", "4511", "High", 320.0, 0.70),
    ("Digital Goods & Gaming", "5816", "High", 55.0, 0.85),
    ("Luxury & Jewelry", "5944", "High", 410.0, 0.75),
]


def build_customers(rng: np.random.Generator, n_customers: int = 600) -> pd.DataFrame:
    segments = ["Mass", "Affluent", "Premium", "Student"]
    seg_probs = [0.52, 0.25, 0.13, 0.10]
    city_indices = rng.integers(0, len(CITIES), size=n_customers)

    rows = []
    for i in range(1, n_customers + 1):
        city, country, region, lat, lon = CITIES[city_indices[i - 1]]
        seg = rng.choice(segments, p=seg_probs)
        age = int(np.clip(rng.normal(39 if seg != "Student" else 22, 11), 19, 76))
        credit_score = int(
            np.clip(
                rng.normal({"Premium": 780, "Affluent": 740, "Mass": 685, "Student": 660}[seg], 38),
                560,
                850,
            )
        )
        income_band = {
            "Student": "<$35K",
            "Mass": rng.choice(["$35K-$75K", "$75K-$120K"], p=[0.65, 0.35]),
            "Affluent": "$120K-$200K",
            "Premium": ">$200K",
        }[seg]
        rows.append(
            {
                "customer_id": f"CUST-{i:04d}",
                "customer_segment": seg,
                "age": age,
                "credit_score": credit_score,
                "income_band": income_band,
                "home_city": city,
                "home_country": country,
                "home_region": region,
                "home_lat": lat,
                "home_lon": lon,
            }
        )
    return pd.DataFrame(rows)


def build_cards(rng: np.random.Generator, customers: pd.DataFrame, n_cards: int = 750) -> pd.DataFrame:
    networks = ["Visa", "Mastercard", "Amex", "Discover"]
    net_probs = [0.48, 0.34, 0.12, 0.06]
    rows = []
    cust_ids = customers["customer_id"].tolist()
    cust_seg = customers.set_index("customer_id")["customer_segment"].to_dict()

    # First 600 cards: 1 per customer; remaining 150: secondary cards
    assigned_custs = cust_ids + list(rng.choice(cust_ids, size=n_cards - len(cust_ids), replace=False))
    for i, cid in enumerate(assigned_custs, start=1):
        seg = cust_seg[cid]
        card_type = {
            "Student": "Classic",
            "Mass": rng.choice(["Classic", "Gold"], p=[0.7, 0.3]),
            "Affluent": rng.choice(["Gold", "Platinum"], p=[0.45, 0.55]),
            "Premium": rng.choice(["Platinum", "Corporate"], p=[0.75, 0.25]),
        }[seg]
        limit_base = {"Classic": 3500, "Gold": 8500, "Platinum": 18000, "Corporate": 30000}[card_type]
        credit_limit = int(round(limit_base * rng.uniform(0.8, 1.35), -2))
        baseline_spend = {"Classic": 42.0, "Gold": 68.0, "Platinum": 115.0, "Corporate": 160.0}[card_type]
        rows.append(
            {
                "card_id": f"CARD-{i:04d}",
                "customer_id": cid,
                "card_network": rng.choice(networks, p=net_probs),
                "card_type": card_type,
                "credit_limit": credit_limit,
                "baseline_ticket": round(baseline_spend * rng.uniform(0.75, 1.30), 2),
                "issue_year": int(rng.integers(2020, 2026)),
                "is_active": 1,
            }
        )
    return pd.DataFrame(rows)


def build_merchants(rng: np.random.Generator, n_merchants: int = 180) -> pd.DataFrame:
    rows = []
    all_cities = CITIES * 3 + INTL_CITIES
    for i in range(1, n_merchants + 1):
        mcc_name, mcc_code, risk_lvl, avg_tkt, sigma = MCC_CONFIG[int(rng.integers(0, len(MCC_CONFIG)))]
        city, country, region, lat, lon = all_cities[int(rng.integers(0, len(all_cities)))]
        # Slight jitter on coordinates within city
        lat_j = round(lat + float(rng.normal(0, 0.05)), 4)
        lon_j = round(lon + float(rng.normal(0, 0.05)), 4)
        rows.append(
            {
                "merchant_id": f"MERCH-{i:04d}",
                "merchant_name": f"{mcc_name.split('&')[0].strip()} Partner #{i:03d}",
                "merchant_category": mcc_name,
                "mcc_code": mcc_code,
                "merchant_risk_tier": risk_lvl,
                "typical_ticket": avg_tkt,
                "ticket_sigma": sigma,
                "city": city,
                "country_code": country,
                "region": region,
                "latitude": lat_j,
                "longitude": lon_j,
            }
        )
    return pd.DataFrame(rows)


def _sample_hour(rng: np.random.Generator) -> int:
    # Realistic diurnal transaction distribution (low between 00:00 and 05:00)
    weights = np.array([
        0.008, 0.005, 0.004, 0.004, 0.006, 0.012,
        0.025, 0.042, 0.058, 0.065, 0.068, 0.072,
        0.076, 0.070, 0.064, 0.062, 0.065, 0.072,
        0.075, 0.068, 0.055, 0.042, 0.028, 0.016,
    ])
    weights = weights / weights.sum()
    return int(rng.choice(np.arange(24), p=weights))


def generate_transactions(
    rng: np.random.Generator,
    customers: pd.DataFrame,
    cards: pd.DataFrame,
    merchants: pd.DataFrame,
    n_legit: int = 49400,
) -> pd.DataFrame:
    start_date = pd.Timestamp("2026-07-01 00:00:00")
    card_cust = cards.merge(customers, on="customer_id", how="left")
    domestic_merchants = merchants[merchants["country_code"] == "US"].reset_index(drop=True)
    intl_merchants = merchants[merchants["country_code"] != "US"].reset_index(drop=True)
    high_risk_merchants = merchants[merchants["merchant_risk_tier"] == "High"].reset_index(drop=True)

    # Index merchants by home city for faster realistic domestic matching
    merch_by_city = {
        city: grp.reset_index(drop=True)
        for city, grp in domestic_merchants.groupby("city")
    }

    records = []
    txn_counter = 1

    # 1. Legitimate transactions (~49,400)
    card_indices = rng.integers(0, len(card_cust), size=n_legit)
    for idx in card_indices:
        c = card_cust.iloc[idx]
        day_offset = int(rng.integers(0, 90))
        hour = _sample_hour(rng)
        minute = int(rng.integers(0, 60))
        second = int(rng.integers(0, 60))
        ts = start_date + pd.Timedelta(days=day_offset, hours=hour, minutes=minute, seconds=second)

        # 88% in home city, 10% other US city, 2% international
        roll = rng.random()
        if roll < 0.88 and c["home_city"] in merch_by_city:
            pool = merch_by_city[c["home_city"]]
            m = pool.iloc[int(rng.integers(0, len(pool)))]
        elif roll < 0.98:
            m = domestic_merchants.iloc[int(rng.integers(0, len(domestic_merchants)))]
        else:
            m = intl_merchants.iloc[int(rng.integers(0, len(intl_merchants)))]

        base_amt = 0.55 * float(c["baseline_ticket"]) + 0.45 * float(m["typical_ticket"])
        amt = round(float(np.clip(rng.lognormal(math.log(max(base_amt, 5.0)), 0.48), 2.50, min(float(c["credit_limit"]) * 0.45, 2200.0))), 2)

        # Realistic channel
        if m["merchant_category"] in ("Online Retail", "Digital Goods & Gaming", "Travel & Airlines"):
            channel = rng.choice(["Online", "Mobile App"], p=[0.7, 0.3])
            is_cnp = 0
        else:
            channel = rng.choice(["POS Chip", "Contactless", "Online"], p=[0.48, 0.37, 0.15])
            is_cnp = 0 if channel == "Online" else 1

        records.append({
            "transaction_id": f"TXN-{txn_counter:06d}",
            "txn_timestamp": ts,
            "card_id": c["card_id"],
            "customer_id": c["customer_id"],
            "merchant_id": m["merchant_id"],
            "merchant_category": m["merchant_category"],
            "city": m["city"],
            "country_code": m["country_code"],
            "region": m["region"],
            "latitude": m["latitude"],
            "longitude": m["longitude"],
            "amount": amt,
            "currency": "USD",
            "channel": channel,
            "is_card_present": is_cnp,
            "is_fraud": 0,
            "fraud_pattern": "Legitimate",
        })
        txn_counter += 1

    # Add ~45 realistic legitimate edge cases (false-positive friction tests):
    # legitimate high-value purchases or rapid two-swipe coffee+tip
    for _ in range(25):
        c = card_cust.iloc[int(rng.integers(0, len(card_cust)))]
        m = high_risk_merchants.iloc[int(rng.integers(0, len(high_risk_merchants)))]
        ts = start_date + pd.Timedelta(days=int(rng.integers(5, 85)), hours=int(rng.integers(10, 21)), minutes=int(rng.integers(0, 60)))
        records.append({
            "transaction_id": f"TXN-{txn_counter:06d}",
            "txn_timestamp": ts,
            "card_id": c["card_id"],
            "customer_id": c["customer_id"],
            "merchant_id": m["merchant_id"],
            "merchant_category": m["merchant_category"],
            "city": m["city"],
            "country_code": m["country_code"],
            "region": m["region"],
            "latitude": m["latitude"],
            "longitude": m["longitude"],
            "amount": round(float(rng.uniform(750, 1450)), 2),
            "currency": "USD",
            "channel": "Online",
            "is_card_present": 0,
            "is_fraud": 0,
            "fraud_pattern": "Legitimate_HighValue",
        })
        txn_counter += 1

    # 2. Fraud Pattern A: High-Velocity Bursts (including explicit midnight crossings!)
    # 45 bursts -> ~185 transactions
    for b_idx in range(45):
        c = card_cust.iloc[int(rng.integers(0, len(card_cust)))]
        burst_len = int(rng.integers(3, 6))
        day_offset = int(rng.integers(1, 88))
        if b_idx < 10:
            # Explicit midnight crossing edge case: starts at 23:54 - 23:58
            base_ts = start_date + pd.Timedelta(days=day_offset, hours=23, minutes=int(rng.integers(54, 59)), seconds=int(rng.integers(0, 50)))
        else:
            base_ts = start_date + pd.Timedelta(days=day_offset, hours=int(rng.integers(0, 23)), minutes=int(rng.integers(0, 50)))

        offset_sec = 0
        for step in range(burst_len):
            m = high_risk_merchants.iloc[int(rng.integers(0, len(high_risk_merchants)))]
            ts = base_ts + pd.Timedelta(seconds=offset_sec)
            offset_sec += int(rng.integers(35, 165))
            amt = round(float(rng.uniform(12.0, 260.0)), 2)
            records.append({
                "transaction_id": f"TXN-{txn_counter:06d}",
                "txn_timestamp": ts,
                "card_id": c["card_id"],
                "customer_id": c["customer_id"],
                "merchant_id": m["merchant_id"],
                "merchant_category": m["merchant_category"],
                "city": m["city"],
                "country_code": m["country_code"],
                "region": m["region"],
                "latitude": m["latitude"],
                "longitude": m["longitude"],
                "amount": amt,
                "currency": "USD",
                "channel": "Online",
                "is_card_present": 0,
                "is_fraud": 1,
                "fraud_pattern": "Velocity_Burst",
            })
            txn_counter += 1

    # 3. Fraud Pattern B: Duplicate Swipe Fraud (45 pairs = 90 txns, same card+merchant+amount within 20-95s)
    for _ in range(45):
        c = card_cust.iloc[int(rng.integers(0, len(card_cust)))]
        m = merchants.iloc[int(rng.integers(0, len(merchants)))]
        ts1 = start_date + pd.Timedelta(days=int(rng.integers(2, 87)), hours=int(rng.integers(0, 23)), minutes=int(rng.integers(0, 55)))
        ts2 = ts1 + pd.Timedelta(seconds=int(rng.integers(15, 95)))
        amt = round(float(rng.uniform(140.0, 680.0)), 2)
        for ts in (ts1, ts2):
            records.append({
                "transaction_id": f"TXN-{txn_counter:06d}",
                "txn_timestamp": ts,
                "card_id": c["card_id"],
                "customer_id": c["customer_id"],
                "merchant_id": m["merchant_id"],
                "merchant_category": m["merchant_category"],
                "city": m["city"],
                "country_code": m["country_code"],
                "region": m["region"],
                "latitude": m["latitude"],
                "longitude": m["longitude"],
                "amount": amt,
                "currency": "USD",
                "channel": "Online",
                "is_card_present": 0,
                "is_fraud": 1,
                "fraud_pattern": "Duplicate_Swipe",
            })
            txn_counter += 1

    # 4. Fraud Pattern C: Impossible Travel (55 pairs = 110 txns: home city then intl within 15-50 mins)
    for _ in range(55):
        c = card_cust.iloc[int(rng.integers(0, len(card_cust)))]
        home_pool = merch_by_city.get(c["home_city"], domestic_merchants)
        m1 = home_pool.iloc[int(rng.integers(0, len(home_pool)))]
        m2 = intl_merchants.iloc[int(rng.integers(0, len(intl_merchants)))]
        ts1 = start_date + pd.Timedelta(days=int(rng.integers(3, 86)), hours=int(rng.integers(7, 22)), minutes=int(rng.integers(0, 50)))
        ts2 = ts1 + pd.Timedelta(minutes=int(rng.integers(12, 48)))

        # First leg (compromise check / local) + second leg (foreign high value)
        records.append({
            "transaction_id": f"TXN-{txn_counter:06d}",
            "txn_timestamp": ts1,
            "card_id": c["card_id"],
            "customer_id": c["customer_id"],
            "merchant_id": m1["merchant_id"],
            "merchant_category": m1["merchant_category"],
            "city": m1["city"],
            "country_code": m1["country_code"],
            "region": m1["region"],
            "latitude": m1["latitude"],
            "longitude": m1["longitude"],
            "amount": round(float(rng.uniform(18.0, 95.0)), 2),
            "currency": "USD",
            "channel": "POS Chip",
            "is_card_present": 1,
            "is_fraud": 0,
            "fraud_pattern": "Legitimate",
        })
        txn_counter += 1

        records.append({
            "transaction_id": f"TXN-{txn_counter:06d}",
            "txn_timestamp": ts2,
            "card_id": c["card_id"],
            "customer_id": c["customer_id"],
            "merchant_id": m2["merchant_id"],
            "merchant_category": m2["merchant_category"],
            "city": m2["city"],
            "country_code": m2["country_code"],
            "region": m2["region"],
            "latitude": m2["latitude"],
            "longitude": m2["longitude"],
            "amount": round(float(rng.uniform(350.0, 2100.0)), 2),
            "currency": "USD",
            "channel": "POS Chip",
            "is_card_present": 1,
            "is_fraud": 1,
            "fraud_pattern": "Impossible_Travel",
        })
        txn_counter += 1

    # 5. Fraud Pattern D: High-Value Amount Outlier (~125 txns)
    for _ in range(125):
        c = card_cust.iloc[int(rng.integers(0, len(card_cust)))]
        m = high_risk_merchants.iloc[int(rng.integers(0, len(high_risk_merchants)))]
        ts = start_date + pd.Timedelta(days=int(rng.integers(1, 89)), hours=int(rng.integers(6, 23)), minutes=int(rng.integers(0, 60)))
        amt = round(float(max(720.0, c["baseline_ticket"] * rng.uniform(8.5, 22.0))), 2)
        records.append({
            "transaction_id": f"TXN-{txn_counter:06d}",
            "txn_timestamp": ts,
            "card_id": c["card_id"],
            "customer_id": c["customer_id"],
            "merchant_id": m["merchant_id"],
            "merchant_category": m["merchant_category"],
            "city": m["city"],
            "country_code": m["country_code"],
            "region": m["region"],
            "latitude": m["latitude"],
            "longitude": m["longitude"],
            "amount": amt,
            "currency": "USD",
            "channel": "Online",
            "is_card_present": 0,
            "is_fraud": 1,
            "fraud_pattern": "Amount_Outlier",
        })
        txn_counter += 1

    # 6. Fraud Pattern E: Midnight High-Risk CNP (~105 txns between 00:00 and 04:59)
    for _ in range(105):
        c = card_cust.iloc[int(rng.integers(0, len(card_cust)))]
        m = high_risk_merchants.iloc[int(rng.integers(0, len(high_risk_merchants)))]
        ts = start_date + pd.Timedelta(
            days=int(rng.integers(1, 89)),
            hours=int(rng.integers(0, 5)),
            minutes=int(rng.integers(0, 60)),
            seconds=int(rng.integers(0, 60)),
        )
        amt = round(float(rng.uniform(280.0, 1450.0)), 2)
        records.append({
            "transaction_id": f"TXN-{txn_counter:06d}",
            "txn_timestamp": ts,
            "card_id": c["card_id"],
            "customer_id": c["customer_id"],
            "merchant_id": m["merchant_id"],
            "merchant_category": m["merchant_category"],
            "city": m["city"],
            "country_code": m["country_code"],
            "region": m["region"],
            "latitude": m["latitude"],
            "longitude": m["longitude"],
            "amount": amt,
            "currency": "USD",
            "channel": "Online",
            "is_card_present": 0,
            "is_fraud": 1,
            "fraud_pattern": "Midnight_HighRisk_CNP",
        })
        txn_counter += 1

    # 7. Subtle stealth frauds (~45 txns that intentionally evade simple thresholds so Recall < 100%)
    for _ in range(45):
        c = card_cust.iloc[int(rng.integers(0, len(card_cust)))]
        m = domestic_merchants.iloc[int(rng.integers(0, len(domestic_merchants)))]
        ts = start_date + pd.Timedelta(days=int(rng.integers(1, 89)), hours=int(rng.integers(10, 20)), minutes=int(rng.integers(0, 60)))
        amt = round(float(rng.uniform(45.0, 180.0)), 2)
        records.append({
            "transaction_id": f"TXN-{txn_counter:06d}",
            "txn_timestamp": ts,
            "card_id": c["card_id"],
            "customer_id": c["customer_id"],
            "merchant_id": m["merchant_id"],
            "merchant_category": m["merchant_category"],
            "city": m["city"],
            "country_code": m["country_code"],
            "region": m["region"],
            "latitude": m["latitude"],
            "longitude": m["longitude"],
            "amount": amt,
            "currency": "USD",
            "channel": "Online",
            "is_card_present": 0,
            "is_fraud": 1,
            "fraud_pattern": "Low_Profile_CNP",
        })
        txn_counter += 1

    df = pd.DataFrame(records)
    df["txn_timestamp"] = pd.to_datetime(df["txn_timestamp"]).dt.strftime("%Y-%m-%d %H:%M:%S")
    return df.sort_values(["txn_timestamp", "transaction_id"]).reset_index(drop=True)


def inject_raw_data_quality_issues(rng: np.random.Generator, df: pd.DataFrame) -> pd.DataFrame:
    """Injects realistic dirty-data defects into raw landing CSV for ETL verification."""
    dirty = df.copy()

    # 1. Missing merchant_category (85 rows)
    null_mcc_idx = rng.choice(dirty.index, size=85, replace=False)
    dirty.loc[null_mcc_idx, "merchant_category"] = np.nan

    # 2. Missing city / country_code (60 rows)
    null_geo_idx = rng.choice(dirty.index, size=60, replace=False)
    dirty.loc[null_geo_idx, "city"] = np.nan
    dirty.loc[null_geo_idx[:30], "country_code"] = np.nan

    # 3. Negative amounts (40 rows) and zero amounts (15 rows)
    non_fraud_idx = dirty[dirty["is_fraud"] == 0].index
    bad_amt_idx = rng.choice(non_fraud_idx, size=55, replace=False)
    dirty.loc[bad_amt_idx[:40], "amount"] = -dirty.loc[bad_amt_idx[:40], "amount"].abs()
    dirty.loc[bad_amt_idx[40:], "amount"] = 0.0

    # 4. Malformed timestamp strings (40 rows in DD/MM/YYYY HH:MM:SS format with spaces)
    bad_ts_idx = rng.choice(dirty.index, size=40, replace=False)
    parsed_sub = pd.to_datetime(dirty.loc[bad_ts_idx, "txn_timestamp"])
    dirty.loc[bad_ts_idx, "txn_timestamp"] = parsed_sub.dt.strftime(" %d/%m/%Y %H:%M:%S ")

    # 5. Channel casing & whitespace drift (150 rows)
    drift_idx = rng.choice(dirty.index, size=150, replace=False)
    dirty.loc[drift_idx[:75], "channel"] = " online "
    dirty.loc[drift_idx[75:], "channel"] = "POS CHIP  "

    # 6. Orphan card IDs (12 invalid rows)
    orphan_rows = dirty.sample(12, random_state=SEED).copy()
    for i, ridx in enumerate(orphan_rows.index, start=1):
        orphan_rows.loc[ridx, "transaction_id"] = f"TXN-ORPHAN-{i:03d}"
        orphan_rows.loc[ridx, "card_id"] = f"CARD-99{i:02d}"
        orphan_rows.loc[ridx, "is_fraud"] = 0
        orphan_rows.loc[ridx, "fraud_pattern"] = "Orphan_Test"

    # 7. Exact duplicate transaction_id rows (125 ETL replay rows)
    dup_rows = dirty.sample(125, random_state=SEED + 1).copy()

    dirty_full = pd.concat([dirty, orphan_rows, dup_rows], ignore_index=True)
    # Shuffle slightly so deduplication isn't trivial
    dirty_full = dirty_full.sample(frac=1.0, random_state=SEED).reset_index(drop=True)
    return dirty_full


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)

    customers = build_customers(rng, n_customers=600)
    cards = build_cards(rng, customers, n_cards=750)
    merchants = build_merchants(rng, n_merchants=180)
    clean_txns = generate_transactions(rng, customers, cards, merchants, n_legit=49400)
    raw_txns = inject_raw_data_quality_issues(rng, clean_txns)

    customers.to_csv(RAW_DIR / "customers_raw.csv", index=False)
    cards.to_csv(RAW_DIR / "cards_raw.csv", index=False)
    merchants.to_csv(RAW_DIR / "merchants_raw.csv", index=False)
    raw_txns.to_csv(RAW_DIR / "credit_card_transactions_raw.csv", index=False)

    print(f"Generated raw dataset in {RAW_DIR}:")
    print(f"  customers_raw.csv: {len(customers):,} rows")
    print(f"  cards_raw.csv:     {len(cards):,} rows")
    print(f"  merchants_raw.csv: {len(merchants):,} rows")
    print(f"  transactions_raw:  {len(raw_txns):,} rows (fraud rows={int(raw_txns['is_fraud'].sum()):,})")


if __name__ == "__main__":
    main()
