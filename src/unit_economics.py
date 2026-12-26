"""
Zippto Night Owl — Step 3: Unit Economics (M2, 18 pts)
Runs sql/ue_*.sql against outputs/data_cleaned/zippto.db, verifies Q6 reconciliation,
computes break-even & store-night distributions + store-cost allocation sensitivities,
and saves CSVs + outputs/unit_economics_summary.md.
"""

from pathlib import Path
import sqlite3
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "outputs" / "data_cleaned" / "zippto.db"
SQL_DIR = ROOT / "sql"
OUT_DIR = ROOT / "outputs"
UE_DIR = OUT_DIR / "unit_economics"
UE_DIR.mkdir(parents=True, exist_ok=True)

NIGHT_STORE_COST = 2300.0
NIGHT_STORES = 16
NIGHTS = 56
TOTAL_NIGHT_FC = NIGHT_STORE_COST * NIGHT_STORES * NIGHTS  # 2,060,800


def main():
    conn = sqlite3.connect(DB_PATH)

    # 1. Execute all SQL waterfall & breakdown tables
    sql_tables = {
        "waterfall_night_vs_day": "ue_01_night_vs_day.sql",
        "waterfall_city_daypart": "ue_02_city_daypart.sql",
        "waterfall_by_hour": "ue_03_by_hour.sql",
        "waterfall_by_hour_band": "ue_04_by_hour_band.sql",
        "night_by_store": "ue_05_by_store.sql",
        "night_by_week": "ue_06_by_week.sql",
        "sensitivity_core": "ue_07_sensitivity.sql",
    }
    dfs = {}
    for name, fname in sql_tables.items():
        q = (SQL_DIR / fname).read_text(encoding="utf-8")
        df = pd.read_sql_query(q, conn)
        df.to_csv(UE_DIR / f"{name}.csv", index=False)
        dfs[name] = df

    # Verify exact reconciliation with Q6 (-631,513.43)
    n_row = dfs["waterfall_night_vs_day"].loc[
        dfs["waterfall_night_vs_day"]["day_part"] == "night"
    ].iloc[0]
    assert abs(n_row["total_cm_inr"] - (-631513.43)) < 0.05, (
        f"Q6 reconciliation failed! Got {n_row['total_cm_inr']}"
    )
    city_night_sum = dfs["waterfall_city_daypart"].loc[
        dfs["waterfall_city_daypart"]["day_part"] == "night", "total_cm_inr"
    ].sum()
    assert abs(city_night_sum - (-631513.43)) < 0.1, (
        f"City night sum mismatch: {city_night_sum}"
    )
    band_night_sum = dfs["waterfall_by_hour_band"].loc[
        dfs["waterfall_by_hour_band"]["hour_band"] == "night (00-04)", "total_cm_inr"
    ].sum()
    assert abs(band_night_sum - (-631513.43)) < 0.1, (
        f"Hour band night sum mismatch: {band_night_sum}"
    )
    store_night_sum = dfs["night_by_store"]["total_cm_inr"].sum()
    assert abs(store_night_sum - (-631513.43)) < 0.1, (
        f"Store night sum mismatch: {store_night_sum}"
    )
    week_night_sum = dfs["night_by_week"]["total_cm_inr"].sum()
    assert abs(week_night_sum - (-631513.43)) < 0.1, (
        f"Week night sum mismatch: {week_night_sum}"
    )
    print("OK — All 5 breakdowns reconcile to Q6 night total: -Rs 631,513.43")

    # 2. Load night orders for detailed break-even, distributions & allocation sensitivity
    night = pd.read_sql_query(
        """
        SELECT o.order_id, o.city, o.store_id, o.order_date_ist,
               CAST(strftime('%H', o.created_at_ist) AS INTEGER) AS hour_ist,
               o.experiment_group, o.gmv, o.discount, o.delivery_fee,
               o.refund_gmv, o.rider_cost_per_order AS rider_cost,
               o.packaging_cost
        FROM orders_delivered o
        WHERE o.since_launch = 1 AND o.is_night = 1
        """,
        conn,
    )
    conn.close()

    night["net_rev"] = 0.22 * (night["gmv"] - night["discount"]) + night["delivery_fee"]
    night["var_cm"] = night["net_rev"] - night["rider_cost"] - night["packaging_cost"]

    # 2a. Break-even analysis (overall + city + actual store-night distribution)
    sn_counts = (
        night.groupby(["city", "store_id", "order_date_ist"])
        .size()
        .reset_index(name="orders")
    )
    be_rows = []
    for label, sub in [("ALL CITIES", night)] + [
        (c, night[night["city"] == c]) for c in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
    ]:
        var_cm = sub["var_cm"].mean()
        avg_gmv = sub["gmv"].mean()
        avg_fee = sub["delivery_fee"].mean()
        avg_disc = sub["discount"].mean()
        be_orders_sn = NIGHT_STORE_COST / var_cm
        n_stores = 16 if label == "ALL CITIES" else 4
        n_sn = n_stores * NIGHTS
        sub_sn = sn_counts if label == "ALL CITIES" else sn_counts[sn_counts["city"] == label]
        actual_mean = sub_sn["orders"].mean()
        gap_pct = 100.0 * (be_orders_sn / actual_mean - 1.0)
        pct_above_be = 100.0 * (sub_sn["orders"] >= be_orders_sn).mean()
        # What fixed cost per order at current volume?
        fc_per_order = (NIGHT_STORE_COST * n_sn) / len(sub)
        shortfall = fc_per_order - var_cm  # extra Rs needed per order to break even
        fee_needed = avg_fee + shortfall
        aov_needed = avg_gmv + shortfall / 0.22
        be_rows.append(
            {
                "scope": label,
                "night_orders": len(sub),
                "store_nights": n_sn,
                "var_cm_per_order": round(var_cm, 2),
                "fixed_cost_per_order": round(fc_per_order, 2),
                "cm_per_order": round(var_cm - fc_per_order, 2),
                "breakeven_orders_per_sn": round(be_orders_sn, 2),
                "actual_mean_orders_per_sn": round(actual_mean, 2),
                "actual_median_sn": round(sub_sn["orders"].median(), 1),
                "actual_p10_sn": round(sub_sn["orders"].quantile(0.10), 1),
                "actual_p90_sn": round(sub_sn["orders"].quantile(0.90), 1),
                "actual_min_sn": int(sub_sn["orders"].min()),
                "actual_max_sn": int(sub_sn["orders"].max()),
                "volume_lift_needed_pct": round(gap_pct, 1),
                "pct_store_nights_profitable": round(pct_above_be, 2),
                "current_avg_fee": round(avg_fee, 2),
                "breakeven_fee_at_curr_vol": round(fee_needed, 2),
                "current_aov": round(avg_gmv, 2),
                "breakeven_aov_at_curr_vol": round(aov_needed, 2),
            }
        )
    be_df = pd.DataFrame(be_rows)
    be_df.to_csv(UE_DIR / "breakeven_analysis.csv", index=False)

    # 2b. Check if ANY store-night, store, hour, or city-hour is margin-positive!
    sn_econ = (
        night.groupby(["city", "store_id", "order_date_ist"])
        .agg(orders=("order_id", "count"), sum_var_cm=("var_cm", "sum"))
        .reset_index()
    )
    sn_econ["total_cm"] = sn_econ["sum_var_cm"] - NIGHT_STORE_COST
    sn_econ["cm_per_order"] = sn_econ["total_cm"] / sn_econ["orders"]
    sn_positive = int((sn_econ["total_cm"] > 0).sum())

    # Hour-level allocation: Rs 575 per night-enabled store per hour per night = 16 * 56 * 575 = Rs 515,200/hour
    hour_fc_each = NIGHT_STORE_COST / 4.0 * NIGHT_STORES * NIGHTS  # 515,200
    hour_alloc = night.groupby("hour_ist").agg(
        orders=("order_id", "count"),
        var_cm_mean=("var_cm", "mean"),
        var_cm_sum=("var_cm", "sum"),
    ).reset_index()
    hour_alloc["fixed_cost_per_hour_pool"] = hour_fc_each
    hour_alloc["fixed_per_order_hour_alloc"] = hour_alloc["fixed_cost_per_hour_pool"] / hour_alloc["orders"]
    hour_alloc["cm_per_order_hour_alloc"] = hour_alloc["var_cm_mean"] - hour_alloc["fixed_per_order_hour_alloc"]
    hour_alloc["total_cm_hour_alloc"] = hour_alloc["var_cm_sum"] - hour_alloc["fixed_cost_per_hour_pool"]
    hour_alloc.to_csv(UE_DIR / "store_cost_alloc_by_hour.csv", index=False)

    # Store-night allocation comparison table by city
    # Method A: per-city (baseline Q6)
    # Method B: per-store-night (Rs 2,300 / orders in that store-night; equivalent per order weighted avg = Rs 2,060,800 / N)
    # Method C: per-hour (Rs 575 / store-night-hour; spread over that city-hour's orders)
    city_sn = night.groupby(["city", "store_id", "order_date_ist"])["order_id"].count().rename("sn_orders").reset_index()
    night = night.merge(city_sn, on=["city", "store_id", "order_date_ist"], how="left")
    night["fc_per_sn"] = NIGHT_STORE_COST / night["sn_orders"]

    city_h = night.groupby(["city", "hour_ist"])["order_id"].count().rename("ch_orders").reset_index()
    night = night.merge(city_h, on=["city", "hour_ist"], how="left")
    night["fc_per_city_hour"] = (NIGHT_STORE_COST / 4.0 * 4 * NIGHTS) / night["ch_orders"]  # Rs 128,800 per city-hour

    city_o = night.groupby("city")["order_id"].count().rename("c_orders").reset_index()
    night = night.merge(city_o, on="city", how="left")
    night["fc_per_city"] = (NIGHT_STORE_COST * 4 * NIGHTS) / night["c_orders"]

    # Allocation summary table
    alloc_rows = []
    for city in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad", "ALL CITIES"]:
        sub = night if city == "ALL CITIES" else night[night["city"] == city]
        for method, col in [
            ("Per city (baseline Q6)", "fc_per_city"),
            ("Per store-night (cost_sheet.json)", "fc_per_sn"),
            ("Per city-hour (Rs 575/store-hr)", "fc_per_city_hour"),
        ]:
            alloc_rows.append(
                {
                    "scope": city,
                    "allocation_method": method,
                    "orders": len(sub),
                    "avg_var_cm": round(sub["var_cm"].mean(), 2),
                    "avg_fixed_per_order": round(sub[col].mean(), 2),
                    "max_fixed_per_order": round(sub[col].max(), 2),
                    "avg_cm_per_order": round((sub["var_cm"] - sub[col]).mean(), 2),
                    "total_fixed_cost": round(sub[col].sum(), 2),
                    "total_cm_inr": round((sub["var_cm"] - sub[col]).sum(), 2),
                }
            )
    alloc_df = pd.DataFrame(alloc_rows)
    alloc_df.to_csv(UE_DIR / "sensitivity_allocation_methods.csv", index=False)

    # Also compare ACTUAL free_delivery vs control cohorts (note volume effect!)
    cohort_rows = []
    for grp, sub in night.groupby("experiment_group"):
        cohort_rows.append(
            {
                "experiment_group": grp,
                "night_orders": len(sub),
                "avg_gmv": round(sub["gmv"].mean(), 2),
                "avg_discount": round(sub["discount"].mean(), 2),
                "avg_delivery_fee": round(sub["delivery_fee"].mean(), 2),
                "avg_net_revenue": round(sub["net_rev"].mean(), 2),
                "avg_var_cm": round(sub["var_cm"].mean(), 2),
                "total_var_cm_inr": round(sub["var_cm"].sum(), 2),
                "breakeven_orders_per_sn_at_group_fee": round(NIGHT_STORE_COST / sub["var_cm"].mean(), 2),
                "fixed_share_half_store_cost": round((TOTAL_NIGHT_FC / 2.0) / len(sub), 2),
                "cm_per_order_half_fc": round(sub["var_cm"].mean() - (TOTAL_NIGHT_FC / 2.0) / len(sub), 2),
            }
        )
    cohort_df = pd.DataFrame(cohort_rows)
    cohort_df.to_csv(UE_DIR / "sensitivity_fee_cohorts.csv", index=False)

    # Print key tables
    print("\n=== WATERFALL: NIGHT VS DAY ===")
    print(dfs["waterfall_night_vs_day"].to_string(index=False))
    print("\n=== WATERFALL: CITY x DAY PART ===")
    print(dfs["waterfall_city_daypart"].to_string(index=False))
    print("\n=== WATERFALL: BY HOUR BAND ===")
    print(dfs["waterfall_by_hour_band"].to_string(index=False))
    print("\n=== WATERFALL: NIGHT HOURS (0-3) WITH PER-HOUR FIXED COST (Rs 575/store-hr) ===")
    print(hour_alloc.to_string(index=False))
    print("\n=== NIGHT BY STORE (TOP 5 & BOTTOM 5) ===")
    print(dfs["night_by_store"].to_string(index=False))
    print(f"\nStore-nights profitable (out of 896): {sn_positive} ({100*sn_positive/len(sn_econ):.1f}%)")
    print("\n=== BREAK-EVEN ANALYSIS ===")
    print(be_df.to_string(index=False))
    print("\n=== SENSITIVITY CORE (SQL) ===")
    print(dfs["sensitivity_core"].to_string(index=False))
    print("\n=== SENSITIVITY: STORE COST ALLOCATION ===")
    print(alloc_df.to_string(index=False))
    print("\n=== SENSITIVITY: ACTUAL FEE COHORTS ===")
    print(cohort_df.to_string(index=False))
    print("\n=== NIGHT BY LAUNCH WEEK ===")
    print(dfs["night_by_week"].to_string(index=False))


if __name__ == "__main__":
    main()
