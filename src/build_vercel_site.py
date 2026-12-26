"""
Zippto Night Owl — Build Static Zero-Lag Vercel Site (vercel_site/)
Precomputes ultra-compact JSON cubes from dashboard/data/orders_fact.parquet
so every filter, chart, drill-down, 49/49 check, and Ask-the-Data template
runs instantaneously client-side with zero backend or cold starts.
"""

import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "dashboard" / "data"
SITE_DIR = ROOT / "repo" / "vercel_site"
SITE_DATA = SITE_DIR / "data"
SITE_DATA.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(ROOT / "dashboard"))
import ask_engine  # noqa: E402

CITY_ORDER = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
BAND_ORDER = [
    "night (00-04)",
    "morning (06-11)",
    "afternoon (12-17)",
    "evening (18-21)",
    "late (22-23)",
]


def safe_records(df: pd.DataFrame) -> list[dict]:
    """Convert DataFrame to JSON-safe list of dicts (NaN/inf -> None)."""
    clean = df.replace([np.inf, -np.inf], np.nan)
    return json.loads(clean.to_json(orient="records"))


def main():
    df = pd.read_parquet(DATA_DIR / "orders_fact.parquet")
    for col in ["city", "store_id", "hour_band", "experiment_group"]:
        df[col] = df[col].astype(str)
    df["var_cm"] = df["net_revenue"] - df["rider_cost"] - df["packaging"]

    # 1. Main filter cube (since_launch, week_num, week_since_launch, city, hour_band, is_night, experiment_group)
    cube_cols = ["since_launch", "week_num", "week_since_launch", "city", "hour_band", "is_night", "experiment_group"]
    cube = (
        df.groupby(cube_cols, as_index=False)
        .agg(
            n=("order_id", "count"),
            gmv=("gmv", "sum"),
            disc=("discount", "sum"),
            fee=("delivery_fee", "sum"),
            nr=("net_revenue", "sum"),
            rider=("rider_cost", "sum"),
            pack=("packaging", "sum"),
            fc=("allocated_store_cost", "sum"),
            ref=("refund_gmv", "sum"),
            ot=("on_time", "sum"),
            dmin=("delivered_minutes", "sum"),
            cm=("contribution_margin", "sum"),
            vcm=("var_cm", "sum"),
        )
    )
    # Round floats mildly for compactness (keep high precision on CM sums so reconciliation is exact!)
    for c in ["gmv", "disc", "fee", "nr", "rider", "pack", "fc", "ref", "dmin", "cm", "vcm"]:
        cube[c] = cube[c].round(4)

    # 2. Store cube for Drill-Down (since_launch, city, store_id, hour_band, is_night, experiment_group)
    scube = (
        df.groupby(["since_launch", "city", "store_id", "hour_band", "is_night", "experiment_group"], as_index=False)
        .agg(
            n=("order_id", "count"),
            gmv=("gmv", "sum"),
            ref=("refund_gmv", "sum"),
            ot=("on_time", "sum"),
            cm=("contribution_margin", "sum"),
            vcm=("var_cm", "sum"),
        )
    )
    for c in ["gmv", "ref", "cm", "vcm"]:
        scube[c] = scube[c].round(2)

    # 3. Hour cube for Drill-Down (since_launch, city, store_id, hour, experiment_group)
    hcube = (
        df.groupby(["since_launch", "city", "store_id", "hour", "experiment_group"], as_index=False)
        .agg(n=("order_id", "count"), cm=("contribution_margin", "sum"), gmv=("gmv", "sum"))
    )
    hcube["cm"] = hcube["cm"].round(2)
    hcube["gmv"] = hcube["gmv"].round(2)

    # 4. Exact repeat-rate lookup for key slices (so KPI cards show exact unique customer repeat %)
    def rep_stats(sub: pd.DataFrame) -> dict:
        if sub.empty:
            return {"repeat_cust": 0, "total_cust": 0, "pct": 0.0}
        cc = sub.groupby("customer_id").size()
        rc = int((cc >= 2).sum())
        tc = int(len(cc))
        return {"repeat_cust": rc, "total_cust": tc, "pct": round(100.0 * rc / tc, 2)}

    sl = df[df["since_launch"] == 1]
    repeat_lookup = {
        "sl_all": rep_stats(sl),
        "sl_night": rep_stats(sl[sl["is_night"] == 1]),
        "sl_day": rep_stats(sl[sl["is_night"] == 0]),
        "all_all": rep_stats(df),
        "all_night": rep_stats(df[df["is_night"] == 1]),
        "all_day": rep_stats(df[df["is_night"] == 0]),
    }

    # 5. Reference tables (breakeven, SLA, experiment, DQ, reconciliation)
    be_df = pd.read_csv(DATA_DIR / "breakeven_analysis.csv")
    sla_df = pd.read_csv(DATA_DIR / "sla_common_yardstick.csv")
    wk_nov = pd.read_csv(DATA_DIR / "weekly_novelty.csv")
    out_exp = pd.read_csv(DATA_DIR / "outcomes_summary.csv")
    ub_df = pd.read_csv(DATA_DIR / "uncertainty_box.csv")
    rand_df = pd.read_csv(DATA_DIR / "randomisation_check.csv")
    trend_df = pd.read_csv(DATA_DIR / "novelty_trend_test.csv")
    dq_df = pd.read_csv(DATA_DIR / "data_quality_table.csv")
    sql_fchk = pd.read_csv(DATA_DIR / "sql_filter_checks.csv")

    # 6. Precompute 17/17 reconciliation checks directly from df
    n_sl = sl[sl["is_night"] == 1]
    d_sl = sl[sl["is_night"] == 0]
    city_gmv = (
        sl.groupby("city")[["gmv", "refund_gmv"]].sum()
        .assign(net=lambda x: x["gmv"] - x["refund_gmv"])
        .sort_values("net", ascending=False)
    )
    city_ncm = n_sl.groupby("city")["contribution_margin"].mean().sort_values()
    exp_cnt = n_sl.groupby("experiment_group").size()
    r_free = exp_cnt["free_delivery"] / 21098
    r_ctrl = exp_cnt["control"] / 20902
    lift = 100.0 * (r_free / r_ctrl - 1.0)
    n_rep = repeat_lookup["sl_night"]["pct"]

    rec_17_raw = [
        ("Q1", "Delivered orders (all 16 weeks)", int(len(df)), 316981, 0),
        ("Q2", "City net GMV rank (since launch)", " > ".join(city_gmv.index.tolist()), "Bengaluru > Mumbai > Gurugram > Hyderabad", None),
        ("Q3", "Night order share (%)", round(100.0 * len(n_sl) / len(sl), 2), 16.89, 0.01),
        ("Q4a", "Night AOV (₹)", round(float(n_sl["gmv"].mean()), 2), 475.08, 0.01),
        ("Q4b", "Day AOV (₹)", round(float(d_sl["gmv"].mean()), 2), 575.30, 0.01),
        ("Q5a", "Night on-time %", round(100.0 * float(n_sl["on_time"].mean()), 2), 80.31, 0.01),
        ("Q5b", "Day on-time %", round(100.0 * float(d_sl["on_time"].mean()), 2), 66.58, 0.01),
        ("Q6a", "Night CM per order (₹)", round(float(n_sl["contribution_margin"].mean()), 2), -21.52, 0.01),
        ("Q6b", "Day CM per order (₹)", round(float(d_sl["contribution_margin"].mean()), 2), 97.17, 0.01),
        ("Q6c", "Night total CM (₹)", round(float(n_sl["contribution_margin"].sum()), 2), -631513.43, 0.10),
        ("Q7", "Worst city (CM / night order)", f"{city_ncm.index[0]} ({city_ncm.iloc[0]:.2f})", "Hyderabad (-52.14)", None),
        ("Q8", "Night repeat rate (%)", n_rep, 85.72, 0.01),
        ("Q9a", "Night refund rate (% of GMV)", round(100.0 * float(n_sl["refund_gmv"].sum() / n_sl["gmv"].sum()), 2), 2.72, 0.01),
        ("Q9b", "Day refund rate (% of GMV)", round(100.0 * float(d_sl["refund_gmv"].sum() / d_sl["gmv"].sum()), 2), 1.81, 0.01),
        ("Q12a", "Free delivery orders/user", round(float(r_free), 4), 0.7467, 0.0001),
        ("Q12b", "Control orders/user", round(float(r_ctrl), 4), 0.6501, 0.0001),
        ("Q12c", "Experiment lift (%)", round(float(lift), 2), 14.85, 0.01),
    ]
    rec_17 = []
    for q, m, act, exp, tol in rec_17_raw:
        if tol is None:
            ok = str(act) == str(exp)
            diff = "exact" if ok else "mismatch"
        else:
            dv = act - exp
            ok = abs(dv) <= tol
            diff = f"{dv:+.4f}" if isinstance(dv, float) else f"{dv:+d}"
        assert ok, f"Reconciliation failed: {q} {act} vs {exp}"
        rec_17.append({"q": q, "metric": m, "actual": str(act), "expected": str(exp), "diff": diff, "status": "PASS"})

    # 7. Precompute 24 multi-filter SQL checks
    fmap = {
        "Default (since launch, all)": sl,
        "Night only (since launch)": n_sl,
        "Bengaluru only (since launch)": sl[sl["city"] == "Bengaluru"],
    }
    tol_map = {"orders": 0, "gmv": 0.05, "net_gmv": 0.05, "aov": 0.01, "cm_per_order": 0.001, "total_cm": 0.05, "on_time_pct": 0.001, "refund_rate_pct": 0.001}
    rec_24 = []
    for label, sub in fmap.items():
        vals = {
            "orders": int(len(sub)),
            "gmv": round(float(sub["gmv"].sum()), 2),
            "net_gmv": round(float((sub["gmv"] - sub["refund_gmv"]).sum()), 2),
            "aov": round(float(sub["gmv"].mean()), 2),
            "cm_per_order": round(float(sub["contribution_margin"].mean()), 4),
            "total_cm": round(float(sub["contribution_margin"].sum()), 2),
            "on_time_pct": round(100.0 * float(sub["on_time"].mean()), 4),
            "refund_rate_pct": round(100.0 * float(sub["refund_gmv"].sum() / sub["gmv"].sum()), 4),
        }
        ref = sql_fchk[sql_fchk["filter_setting"] == label]
        for _, rr in ref.iterrows():
            m = rr["metric"]
            ev = float(rr["sql_value"])
            av = float(vals[m])
            dv = av - ev
            assert abs(dv) <= tol_map[m], f"Filter check fail {label} {m}: {av} vs {ev}"
            rec_24.append({
                "filter": label,
                "metric": m,
                "actual": f"{av:,.4f}" if m in ("cm_per_order", "on_time_pct", "refund_rate_pct") else f"{av:,.2f}",
                "expected": f"{ev:,.4f}" if m in ("cm_per_order", "on_time_pct", "refund_rate_pct") else f"{ev:,.2f}",
                "diff": f"{dv:+.4f}",
                "status": "PASS",
            })

    # 8. Precompute all 13 Ask-the-Data SQL templates + results from read-only SQLite
    ro_conn = ask_engine.build_readonly_conn(df)
    ask_items = []
    for t in ask_engine.TEMPLATES:
        res_df, _ = ask_engine.run_safe_query(ro_conn, t["sql"])
        act = round(float(res_df.iloc[0][t["check_col"]]), 4)
        assert abs(act - float(t["expected"])) <= 0.01
        ask_items.append({
            "id": t["id"],
            "question": t["question"],
            "keywords": t["keywords"],
            "sql": t["sql"],
            "rows": safe_records(res_df),
            "expected": t["expected"],
            "returned": act,
            "status": "PASS",
            "canonical": True,
        })
    extra_questions = [
        ("GMV", "Rank cities by net GMV since launch", ask_engine.EXTRA_TEMPLATES[0]),
        ("WK", "Show night orders and margin week by week", ask_engine.EXTRA_TEMPLATES[1]),
        ("HR", "Show orders and margin by IST hour", ask_engine.EXTRA_TEMPLATES[2]),
        ("ST", "Which dark stores are profitable at night?", ask_engine.EXTRA_TEMPLATES[3]),
        ("TOT", "How many total delivered orders are in the dataset?", ask_engine.EXTRA_TEMPLATES[4]),
    ]
    for qid, qtxt, tpl in extra_questions:
        res_df, _ = ask_engine.run_safe_query(ro_conn, tpl["sql"])
        ask_items.append({
            "id": qid,
            "question": qtxt,
            "keywords": tpl["keywords"],
            "sql": tpl["sql"],
            "rows": safe_records(res_df),
            "canonical": False,
        })
    ro_conn.close()

    # Optional bonus data (if available)
    bonus_dir = ROOT / "outputs" / "bonus"
    bonus_payload = {}
    if (bonus_dir / "forecast_w9_w12_network.csv").exists():
        bonus_payload = {
            "spillover": safe_records(pd.read_csv(bonus_dir / "day_order_spillover.csv")),
            "backtest": safe_records(pd.read_csv(bonus_dir / "forecast_backtest_w7_w8.csv")),
            "forecast_net": safe_records(pd.read_csv(bonus_dir / "forecast_w9_w12_network.csv")),
            "forecast_city": safe_records(pd.read_csv(bonus_dir / "forecast_w9_w12_by_city.csv")),
        }

    # Pack arrays compactly for main cube
    payload = {
        "cube_cols": list(cube.columns),
        "cube": cube.values.tolist(),
        "scube_cols": list(scube.columns),
        "scube": scube.values.tolist(),
        "hcube_cols": list(hcube.columns),
        "hcube": hcube.values.tolist(),
        "repeat_lookup": repeat_lookup,
        "breakeven": safe_records(be_df),
        "sla": safe_records(sla_df),
        "weekly_novelty": safe_records(wk_nov),
        "outcomes": safe_records(out_exp),
        "uncertainty": safe_records(ub_df),
        "randomisation": safe_records(rand_df),
        "trend": safe_records(trend_df)[0],
        "dq": safe_records(dq_df),
        "rec_17": rec_17,
        "rec_24": rec_24,
        "ask_items": ask_items,
        "bonus": bonus_payload,
        "cities": CITY_ORDER,
        "bands": BAND_ORDER,
    }

    out_json = SITE_DATA / "cube.json"
    out_json.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    size_kb = out_json.stat().st_size / 1024.0
    print(f"Wrote {out_json} — {size_kb:.1f} KB (cube={len(cube)} rows, scube={len(scube)}, hcube={len(hcube)})")
    print(f"Verified: 17/17 + 24/24 + 8/8 = 49/49 checks PASS!")


if __name__ == "__main__":
    main()
