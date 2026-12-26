"""
Zippto Night Owl — Build Dashboard Fact Table (Step 5, M5)
Reads cleaned data from outputs/data_cleaned/zippto.db and writes a compact,
self-contained dashboard/data/ folder ready for Streamlit Community Cloud.
"""

from pathlib import Path
import shutil
import sqlite3
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "outputs" / "data_cleaned" / "zippto.db"
EXP_SRC = ROOT / "outputs" / "experiment"
DASH_DATA = ROOT / "dashboard" / "data"
DASH_DATA.mkdir(parents=True, exist_ok=True)


def main():
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query(
        """
        SELECT
            order_id,
            customer_id,
            city,
            store_id,
            created_at_ist AS created_ist,
            order_date_ist AS date,
            week_num,
            launch_week_num AS week_since_launch,
            hour_ist AS hour,
            is_night,
            since_launch,
            experiment_group,
            gmv,
            discount,
            delivery_fee,
            net_revenue,
            rider_cost_per_order AS rider_cost,
            packaging_cost AS packaging,
            night_store_cost_city_alloc AS allocated_store_cost,
            refund_gmv,
            promised_minutes,
            delivered_minutes,
            on_time,
            contribution_margin
        FROM orders_delivered
        """,
        conn,
    )
    conn.close()

    # Hour band mapping matching Step 3
    conditions = [
        df["hour"].between(0, 3),
        df["hour"].between(6, 11),
        df["hour"].between(12, 17),
        df["hour"].between(18, 21),
    ]
    choices = [
        "night (00-04)",
        "morning (06-11)",
        "afternoon (12-17)",
        "evening (18-21)",
    ]
    df["hour_band"] = np.select(conditions, choices, default="late (22-23)")

    # Recompute exact unrounded float64 economics so sums match SQLite to 0.00
    df["net_revenue"] = 0.22 * (df["gmv"] - df["discount"]) + df["delivery_fee"]
    df["contribution_margin"] = (
        df["net_revenue"]
        - df["rider_cost"]
        - df["packaging"]
        - df["allocated_store_cost"]
    )

    # Optimize dtypes for compact parquet & instant Streamlit loading
    for col in ["city", "store_id", "hour_band", "experiment_group"]:
        df[col] = df[col].astype("category")
    for col in ["week_num", "week_since_launch", "hour", "is_night", "since_launch", "on_time"]:
        df[col] = df[col].astype("int8")

    # Enforce exact column order requested
    cols = [
        "order_id",
        "customer_id",
        "city",
        "store_id",
        "created_ist",
        "date",
        "week_num",
        "week_since_launch",
        "hour",
        "hour_band",
        "is_night",
        "since_launch",
        "experiment_group",
        "gmv",
        "discount",
        "delivery_fee",
        "net_revenue",
        "rider_cost",
        "packaging",
        "allocated_store_cost",
        "refund_gmv",
        "promised_minutes",
        "delivered_minutes",
        "on_time",
        "contribution_margin",
    ]
    df = df[cols]

    pq_path = DASH_DATA / "orders_fact.parquet"
    df.to_parquet(pq_path, index=False, compression="snappy")
    size_mb = pq_path.stat().st_size / (1024 * 1024)
    print(f"Wrote {pq_path} — {len(df):,} rows, {size_mb:.2f} MB")
    assert size_mb < 50.0, f"Parquet too large: {size_mb:.2f} MB"

    # Copy small experiment & summary CSVs for self-contained Streamlit Cloud deploy
    for fname in [
        "outcomes_summary.csv",
        "weekly_novelty.csv",
        "randomisation_check.csv",
        "power_mde.csv",
        "heterogeneity_by_city.csv",
        "novelty_trend_test.csv",
    ]:
        shutil.copy2(EXP_SRC / fname, DASH_DATA / fname)
    # Also copy DQ summary & breakeven for context tab/notes
    shutil.copy2(ROOT / "outputs" / "data_quality_table.csv", DASH_DATA / "data_quality_table.csv")
    shutil.copy2(ROOT / "outputs" / "unit_economics" / "breakeven_analysis.csv", DASH_DATA / "breakeven_analysis.csv")
    print(f"Copied experiment & reference CSVs into {DASH_DATA}")

    # Quick sanity reconciliation print
    sl = df[df["since_launch"] == 1]
    n = sl[sl["is_night"] == 1]
    d = sl[sl["is_night"] == 0]
    n_rep = (n.groupby("customer_id").size() >= 2).mean() * 100
    print(
        f"Check Q1={len(df):,}, Q3={100*len(n)/len(sl):.2f}%, "
        f"Q4={n.gmv.mean():.2f}/{d.gmv.mean():.2f}, "
        f"Q5={100*n.on_time.mean():.2f}%/{100*d.on_time.mean():.2f}%, "
        f"Q6={n.contribution_margin.mean():.2f}/{d.contribution_margin.mean():.2f}, "
        f"Q8={n_rep:.2f}%, "
        f"Q9={100*n.refund_gmv.sum()/n.gmv.sum():.2f}%/{100*d.refund_gmv.sum()/d.gmv.sum():.2f}%"
    )


if __name__ == "__main__":
    main()
