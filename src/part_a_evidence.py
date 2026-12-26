"""
Zippto Night Owl — Step 8 Part A: Evidence & Visuals Builder
Generates:
  - outputs/unit_economics/sla_common_yardstick.csv
  - outputs/experiment/uncertainty_box.csv
  - dashboard/data/sql_filter_checks.csv (exact SQL reference for 3 filter settings)
  - outputs/charts/night_margin_decomposition.png (high-res chart for report)
"""

from pathlib import Path
import sqlite3
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "outputs" / "data_cleaned" / "zippto.db"
SQL_DIR = ROOT / "sql"
OUT_DIR = ROOT / "outputs"
CHART_DIR = OUT_DIR / "charts"
DASH_DATA = ROOT / "dashboard" / "data"
CHART_DIR.mkdir(parents=True, exist_ok=True)


def main():
    conn = sqlite3.connect(DB_PATH)

    # 1. Fair On-Time Comparison (SQL + exact median/P90 in pandas)
    sla_sql = pd.read_sql_query((SQL_DIR / "sla_common_yardstick.sql").read_text(), conn)
    raw_deliv = pd.read_sql_query(
        "SELECT day_part, delivered_minutes FROM orders_delivered WHERE since_launch = 1",
        conn,
    )
    pcts = (
        raw_deliv.groupby("day_part")["delivered_minutes"]
        .agg(
            median_delivered_min="median",
            p90_delivered_min=lambda s: float(np.percentile(s, 90)),
            p95_delivered_min=lambda s: float(np.percentile(s, 95)),
            max_delivered_min="max",
        )
        .reset_index()
    )
    sla = sla_sql.merge(pcts, on="day_part", how="left")
    sla.to_csv(OUT_DIR / "unit_economics" / "sla_common_yardstick.csv", index=False)
    sla.to_csv(DASH_DATA / "sla_common_yardstick.csv", index=False)
    print("=== A.4 FAIR ON-TIME COMPARISON ===")
    print(sla.to_string(index=False))

    # 2. Honest Experiment Uncertainty Box
    out_exp = pd.read_csv(OUT_DIR / "experiment" / "outcomes_summary.csv")
    power_df = pd.read_csv(OUT_DIR / "experiment" / "power_mde.csv")
    mde_map = {
        "a) Night conversion (% users >=1 order)": "MDE 1.12 pp (5.28% rel) — underpowered for +0.35 pp gap",
        "b1) Night orders per assigned user": "MDE 0.0399 (6.13% rel) — powered; note faded to 0% by W8",
        "c) Night AOV (Rs, clustered by user)": "User-clustered SE — no basket size shift",
        "d1) Night variable CM per assigned user (Rs)": "MDE Rs 2.70 (6.70% rel) — overwhelmingly negative",
        "e1) Day orders per assigned user": "MDE 0.0826 (2.41% rel) — no halo or cannibalisation >=2.4%",
        "e3) Total (day+night) var CM per user (Rs)": "Noisy day variance (+Rs 5.01, p=0.106) widens uncertainty",
    }
    verdict_map = {
        "a) Night conversion (% users >=1 order)": "NOISE (underpowered)",
        "b1) Night orders per assigned user": "CLEAR cumulative (but fades to 0% in W8)",
        "b2) Night orders per converting user*": "DESCRIPTIVE ONLY (selection caveat)",
        "c) Night AOV (Rs, clustered by user)": "NOISE (flat)",
        "d1) Night variable CM per assigned user (Rs)": "CLEAR (negative)",
        "d2) Night variable CM after refunds per user (Rs)": "CLEAR (negative)",
        "d3) Night total CM per user (after store cost, Rs)": "CLEAR (negative)",
        "e1) Day orders per assigned user": "NOISE (no detectable spillover)",
        "e2) Day variable CM per assigned user (Rs)": "NOISE (flat)",
        "e3) Total (day+night) var CM per user (Rs)": "UNCLEAR / SUGGESTIVE (Holm p=0.081)",
        "e4) Total (day+night) full CM per user (Rs)": "UNCLEAR / SUGGESTIVE (raw p=0.029)",
    }
    ub = out_exp[["outcome", "diff", "ci_lo", "ci_hi", "p_value", "p_holm_6"]].copy()
    ub["verdict"] = ub["outcome"].map(verdict_map)
    ub["power_note"] = ub["outcome"].map(lambda k: mde_map.get(k, "—"))
    ub.to_csv(OUT_DIR / "experiment" / "uncertainty_box.csv", index=False)
    ub.to_csv(DASH_DATA / "uncertainty_box.csv", index=False)
    print("\n=== A.2 EXPERIMENT UNCERTAINTY BOX ===")
    print(ub[["outcome", "diff", "ci_lo", "ci_hi", "p_value", "p_holm_6", "verdict"]].to_string(index=False))

    # 3. SQL Reference for 3 Dashboard Filter Settings (Default, Night only, Bengaluru only)
    filter_defs = [
        ("Default (since launch, all)", "since_launch = 1"),
        ("Night only (since launch)", "since_launch = 1 AND is_night = 1"),
        ("Bengaluru only (since launch)", "since_launch = 1 AND city = 'Bengaluru'"),
    ]
    chk_rows = []
    for label, where_sql in filter_defs:
        q = f"""
        SELECT
            COUNT(*) AS orders,
            SUM(gmv) AS gmv,
            SUM(gmv - refund_gmv) AS net_gmv,
            AVG(gmv) AS aov,
            AVG(0.22 * (gmv - discount) + delivery_fee - rider_cost_per_order - packaging_cost - night_store_cost_city_alloc) AS cm_per_order,
            SUM(0.22 * (gmv - discount) + delivery_fee - rider_cost_per_order - packaging_cost - night_store_cost_city_alloc) AS total_cm,
            100.0 * AVG(on_time) AS on_time_pct,
            100.0 * SUM(refund_gmv) / SUM(gmv) AS refund_rate_pct
        FROM orders_delivered
        WHERE {where_sql}
        """
        row = pd.read_sql_query(q, conn).iloc[0]
        for metric, val in [
            ("orders", int(row["orders"])),
            ("gmv", round(float(row["gmv"]), 2)),
            ("net_gmv", round(float(row["net_gmv"]), 2)),
            ("aov", round(float(row["aov"]), 2)),
            ("cm_per_order", round(float(row["cm_per_order"]), 4)),
            ("total_cm", round(float(row["total_cm"]), 2)),
            ("on_time_pct", round(float(row["on_time_pct"]), 4)),
            ("refund_rate_pct", round(float(row["refund_rate_pct"]), 4)),
        ]:
            chk_rows.append({"filter_setting": label, "metric": metric, "sql_value": val})
    chk_df = pd.DataFrame(chk_rows)
    chk_df.to_csv(DASH_DATA / "sql_filter_checks.csv", index=False)
    print("\n=== A.5 SQL 3-FILTER REFERENCE (24 CHECKS) ===")
    print(chk_df.to_string(index=False))

    conn.close()

    # 4. High-res Decomposition Chart (Night Margin by City + Break-Even vs Actual)
    be = pd.read_csv(OUT_DIR / "unit_economics" / "breakeven_analysis.csv")
    be_c = be[be["scope"].isin(["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"])].copy()
    order = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
    be_c["scope"] = pd.Categorical(be_c["scope"], categories=order, ordered=True)
    be_c = be_c.sort_values("scope").reset_index(drop=True)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.8), gridspec_kw={"width_ratios": [1.15, 1]})
    fig.patch.set_facecolor("white")
    fig.suptitle(
        "Night Earns Money Per Order — Losses Come From Fixed Cost Over Too Few Orders",
        fontsize=12.8, fontweight="bold", color="#0f172a", y=0.98
    )

    x = np.arange(len(order))
    var_vals = be_c["var_cm_per_order"].values
    fc_vals = -be_c["fixed_cost_per_order"].values
    net_vals = be_c["cm_per_order"].values

    b1 = ax1.bar(x, var_vals, width=0.58, color="#16a34a", label="Variable margin (before store cost)")
    b2 = ax1.bar(x, fc_vals, width=0.58, color="#dc2626", alpha=0.88, label="Fixed store cost (₹2,300/store-night)")
    ax1.scatter(x, net_vals, color="#0f172a", s=70, zorder=5, marker="D", label="Net CM / order")
    ax1.axhline(0, color="#334155", linewidth=1.0)
    ax1.set_xticks(x)
    ax1.set_xticklabels(order, fontsize=10, fontweight="bold")
    ax1.set_ylabel("₹ per night order", fontsize=10)
    ax1.set_title("Per-Order Margin Split (₹)", fontsize=11, fontweight="bold", color="#1e3a8a", pad=10)
    ax1.set_ylim(-128, 72)
    ax1.grid(axis="y", linestyle="--", alpha=0.35)
    ax1.legend(loc="lower left", fontsize=7.8, frameon=True, facecolor="white")

    for i in range(len(order)):
        ax1.text(i, var_vals[i] + 2.5, f"+₹{var_vals[i]:.0f}", ha="center", va="bottom", fontsize=8.5, fontweight="bold", color="#15803d")
        ax1.text(i, fc_vals[i] - 3.0, f"−₹{abs(fc_vals[i]):.0f}", ha="center", va="top", fontsize=8.5, fontweight="bold", color="#b91c1c")
        offset = 5.5 if net_vals[i] > -15 else 6.0
        ax1.text(i, net_vals[i] + offset, f"Net {net_vals[i]:+.2f}", ha="center", va="bottom", fontsize=7.3, color="#0f172a",
                 bbox=dict(boxstyle="round,pad=0.18", facecolor="#fef3c7", edgecolor="#cbd5e1", lw=0.6))

    # Panel 2: Actual mean vs Break-even orders per store-night
    act_vals = be_c["actual_mean_orders_per_sn"].values
    be_vals = be_c["breakeven_orders_per_sn"].values
    w = 0.34
    ax2.bar(x - w/2, act_vals, width=w, color="#2563eb", label="Actual mean orders / store-night")
    ax2.bar(x + w/2, be_vals, width=w, color="#64748b", alpha=0.75, label="Break-even orders / store-night")
    ax2.set_xticks(x)
    ax2.set_xticklabels(order, fontsize=10, fontweight="bold")
    ax2.set_ylabel("Orders per store per night", fontsize=10)
    ax2.set_title("Store-Night Volume: Actual vs Break-Even", fontsize=11, fontweight="bold", color="#1e3a8a", pad=10)
    ax2.set_ylim(0, 62)
    ax2.grid(axis="y", linestyle="--", alpha=0.35)
    ax2.legend(loc="upper right", fontsize=7.8, frameon=True, facecolor="white")

    for i in range(len(order)):
        ax2.text(i - w/2, act_vals[i] + 1.1, f"{act_vals[i]:.1f}", ha="center", va="bottom", fontsize=8.5, fontweight="bold", color="#1d4ed8")
        ax2.text(i + w/2, be_vals[i] + 1.1, f"{be_vals[i]:.1f}", ha="center", va="bottom", fontsize=8.5, color="#334155")

    fig.text(0.5, 0.01, "Source: Cleaned Zippto Night Owl data (28 Sep – 22 Nov 2026 IST; 29,343 night orders, 16 night-enabled stores, 56 nights).",
             ha="center", fontsize=8, color="#64748b")
    plt.tight_layout(rect=[0, 0.04, 1, 0.93])
    out_png = CHART_DIR / "night_margin_decomposition.png"
    plt.savefig(out_png, dpi=180, bbox_inches="tight")
    plt.close(fig)
    print(f"\nSaved chart: {out_png}")


if __name__ == "__main__":
    main()
