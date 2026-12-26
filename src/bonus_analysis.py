"""
Zippto Night Owl — Step 8 Part B: Bonus Analyses (+30)
  1. Day-order spillover: causal ITT vs observational DiD vs within-user paired check
  2. 4-week night demand forecast by city (W9–W12 post-launch) + W7–W8 backtest vs naive
Saves CSVs to outputs/bonus/ and dashboard/data/, plus chart outputs/charts/night_demand_forecast.png.
"""

from pathlib import Path
import sqlite3
import numpy as np
import pandas as pd
from scipy import stats
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "outputs" / "data_cleaned" / "zippto.db"
OUT_DIR = ROOT / "outputs"
BONUS_DIR = OUT_DIR / "bonus"
CHART_DIR = OUT_DIR / "charts"
DASH_DATA = ROOT / "dashboard" / "data"
BONUS_DIR.mkdir(parents=True, exist_ok=True)
CHART_DIR.mkdir(parents=True, exist_ok=True)

RNG = np.random.default_rng(42)
NIGHT_FIXED_PER_CITY_WEEK = 2300.0 * 4 * 7  # Rs 64,400 / city / week
CITIES = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]


def welch(x_t, x_c):
    x_t, x_c = np.asarray(x_t, float), np.asarray(x_c, float)
    nt, nc = len(x_t), len(x_c)
    mt, mc = x_t.mean(), x_c.mean()
    vt, vc = x_t.var(ddof=1), x_c.var(ddof=1)
    diff = mt - mc
    se = np.sqrt(vt / nt + vc / nc)
    df = (vt / nt + vc / nc) ** 2 / ((vt / nt) ** 2 / (nt - 1) + (vc / nc) ** 2 / (nc - 1))
    t = diff / se
    p = 2 * stats.t.sf(abs(t), df)
    tc = stats.t.ppf(0.975, df)
    return mt, mc, diff, diff - tc * se, diff + tc * se, p


def boot_ci(x_t, x_c, n_boot=2000):
    x_t, x_c = np.asarray(x_t, float), np.asarray(x_c, float)
    nt, nc = len(x_t), len(x_c)
    diffs = np.empty(n_boot)
    for s in range(0, n_boot, 200):
        e = min(s + 200, n_boot)
        b = e - s
        diffs[s:e] = x_t[RNG.integers(0, nt, (b, nt))].mean(1) - x_c[RNG.integers(0, nc, (b, nc))].mean(1)
    return float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))


def main():
    conn = sqlite3.connect(DB_PATH)

    # ------------------------------------------------------------------
    # B.1 DAY-ORDER SPILLOVER
    # ------------------------------------------------------------------
    users = pd.read_sql_query(
        """
        WITH pre AS (
            SELECT customer_id,
                   COUNT(*) AS pre_day_orders,
                   SUM(gmv) AS pre_day_gmv
            FROM orders_delivered
            WHERE since_launch = 0 AND is_night = 0
            GROUP BY customer_id
        ),
        post AS (
            SELECT customer_id,
                   SUM(CASE WHEN is_night = 0 THEN 1 ELSE 0 END) AS post_day_orders,
                   SUM(CASE WHEN is_night = 1 THEN 1 ELSE 0 END) AS post_night_orders
            FROM orders_delivered
            WHERE since_launch = 1
            GROUP BY customer_id
        )
        SELECT ea.customer_id, ea.experiment_group, c.city,
               CAST(julianday('2026-09-28') - julianday(c.signup_date) AS REAL) AS tenure_days,
               COALESCE(pre.pre_day_orders, 0) AS pre_day_orders,
               COALESCE(pre.pre_day_gmv, 0.0) AS pre_day_gmv,
               COALESCE(post.post_day_orders, 0) AS post_day_orders,
               COALESCE(post.post_night_orders, 0) AS post_night_orders
        FROM experiment_assignment ea
        JOIN customers c ON ea.customer_id = c.customer_id
        LEFT JOIN pre ON ea.customer_id = pre.customer_id
        LEFT JOIN post ON ea.customer_id = post.customer_id
        """,
        conn,
    )
    users["is_night_user"] = (users["post_night_orders"] >= 1).astype(int)
    users["delta_day_orders"] = users["post_day_orders"] - users["pre_day_orders"]

    # (a) Causal ITT: free_delivery vs control
    f_u = users[users["experiment_group"] == "free_delivery"]
    c_u = users[users["experiment_group"] == "control"]
    mf, mc, df_c, lo_c, hi_c, p_c = welch(f_u["post_day_orders"], c_u["post_day_orders"])
    mde_day = (stats.norm.ppf(0.975) + stats.norm.ppf(0.80)) * c_u["post_day_orders"].std(ddof=1) * np.sqrt(1/len(f_u) + 1/len(c_u))

    # (b) Observational DiD: night users (>=1 night order) vs non-night users
    nu = users[users["is_night_user"] == 1]
    ou = users[users["is_night_user"] == 0]
    mt_pre, mc_pre, d_pre, lo_pre, hi_pre, p_pre = welch(nu["pre_day_orders"], ou["pre_day_orders"])
    mt_post, mc_post, d_post, lo_post, hi_post, p_post = welch(nu["post_day_orders"], ou["post_day_orders"])
    mt_did, mc_did, did_est, lo_did, hi_did, p_did = welch(nu["delta_day_orders"], ou["delta_day_orders"])
    b_lo_did, b_hi_did = boot_ci(nu["delta_day_orders"], ou["delta_day_orders"], n_boot=2000)

    # Selection bias check: tenure & city mix
    ten_nu, ten_ou, ten_diff, _, _, ten_p = welch(nu["tenure_days"], ou["tenure_days"])
    city_ct = pd.crosstab(users["city"], users["is_night_user"], normalize="columns") * 100.0

    # (d) Paired within-user check for night users (post minus pre day orders)
    paired_t, paired_p = stats.ttest_rel(nu["post_day_orders"], nu["pre_day_orders"])
    # Also weekly pre (W1-W8) vs post (Launch W1-W8) for night users
    wk_nu_df = pd.read_sql_query(
        """
        WITH nu AS (
            SELECT DISTINCT customer_id FROM orders_delivered
            WHERE since_launch = 1 AND is_night = 1
        )
        SELECT o.week_num, COUNT(*) AS day_orders
        FROM orders_delivered o
        JOIN nu ON o.customer_id = nu.customer_id
        WHERE o.is_night = 0
        GROUP BY o.week_num
        ORDER BY o.week_num
        """,
        conn,
    )
    wk_nu_df["period"] = np.where(wk_nu_df["week_num"] <= 8, "Pre-launch (W1-W8)", "Post-launch (Launch W1-W8)")
    wk_nu_df["day_orders_per_night_user"] = wk_nu_df["day_orders"] / len(nu)
    wk_nu_df.to_csv(BONUS_DIR / "night_users_weekly_day_orders.csv", index=False)

    # Check if night users are ALSO balanced across free_delivery/control (sanity)
    spill_rows = [
        {"analysis": "a) Causal ITT: Free vs Control (post day orders/user)", "group_1_mean": round(mf, 4), "group_2_mean": round(mc, 4), "diff": round(df_c, 4), "ci_lo": round(lo_c, 4), "ci_hi": round(hi_c, 4), "p_value": round(p_c, 4), "note": f"MDE={mde_day:.4f} ({100*mde_day/mc:.2f}% rel); CAUSAL — trust this"},
        {"analysis": "b1) Obs. PRE-launch day orders/user (night vs others)", "group_1_mean": round(mt_pre, 4), "group_2_mean": round(mc_pre, 4), "diff": round(d_pre, 4), "ci_lo": round(lo_pre, 4), "ci_hi": round(hi_pre, 4), "p_value": float(f"{p_pre:.2e}"), "note": "Selection bias baseline gap"},
        {"analysis": "b2) Obs. POST-launch day orders/user (night vs others)", "group_1_mean": round(mt_post, 4), "group_2_mean": round(mc_post, 4), "diff": round(d_post, 4), "ci_lo": round(lo_post, 4), "ci_hi": round(hi_post, 4), "p_value": float(f"{p_post:.2e}"), "note": "Confounded by pre-launch gap"},
        {"analysis": "b3) Obs. DiD (post - pre day orders, night vs others)", "group_1_mean": round(mt_did, 4), "group_2_mean": round(mc_did, 4), "diff": round(did_est, 4), "ci_lo": round(lo_did, 4), "ci_hi": round(hi_did, 4), "p_value": round(p_did, 4), "note": f"Boot 95% CI [{b_lo_did:.4f}, {b_hi_did:.4f}]; observational only"},
        {"analysis": "d) Within-user paired: Night users post vs pre day orders", "group_1_mean": round(nu["post_day_orders"].mean(), 4), "group_2_mean": round(nu["pre_day_orders"].mean(), 4), "diff": round(nu["delta_day_orders"].mean(), 4), "ci_lo": np.nan, "ci_hi": np.nan, "p_value": round(paired_p, 4), "note": f"n={len(nu):,} night users; paired t={paired_t:.2f}"},
    ]
    spill_df = pd.DataFrame(spill_rows)
    spill_df.to_csv(BONUS_DIR / "day_order_spillover.csv", index=False)

    print("=== B.1 DAY-ORDER SPILLOVER ===")
    print(spill_df.to_string(index=False))
    print(f"Night users n={len(nu):,} | Other users n={len(ou):,}")
    print(f"Tenure: night users={ten_nu:.1f}d vs others={ten_ou:.1f}d (diff={ten_diff:+.1f}d, p={ten_p:.4f})")
    print("City mix % (0=non-night, 1=night users):")
    print(city_ct.round(2).to_string())

    # ------------------------------------------------------------------
    # B.2 4-WEEK NIGHT DEMAND FORECAST BY CITY (W9–W12) + BACKTEST
    # ------------------------------------------------------------------
    wk_city = pd.read_sql_query(
        """
        SELECT city, launch_week_num AS week_num,
               COUNT(*) AS night_orders,
               AVG(0.22 * (gmv - discount) + delivery_fee - rider_cost_per_order - packaging_cost) AS var_cm_curr,
               AVG(0.22 * (gmv - discount) + 25.0 - rider_cost_per_order - packaging_cost) AS var_cm_fee25
        FROM orders_delivered
        WHERE since_launch = 1 AND is_night = 1
        GROUP BY city, launch_week_num
        ORDER BY city, launch_week_num
        """,
        conn,
    )
    conn.close()

    bt_rows = []
    fc_rows = []
    for city in CITIES:
        sub = wk_city[wk_city["city"] == city].sort_values("week_num")
        y = sub["night_orders"].values.astype(float)
        w = sub["week_num"].values.astype(float)

        # Backtest: fit on W1–W6, predict W7–W8
        w_tr, y_tr = w[:6], y[:6]
        y_te = y[6:]
        slope_tr, int_tr, _, _, _ = stats.linregress(w_tr, y_tr)
        pred_lin_bt = int_tr + slope_tr * np.array([7.0, 8.0])
        pred_naive_bt = np.array([y_tr[-1], y_tr[-1]])
        mape_lin = 100.0 * np.mean(np.abs(y_te - pred_lin_bt) / y_te)
        mape_naive = 100.0 * np.mean(np.abs(y_te - pred_naive_bt) / y_te)
        # Also test damped trend (0.5 damping on slope after W6) — practical for fading launch spikes!
        pred_damp_bt = np.array([y_tr[-1] + 0.5 * slope_tr * 1, y_tr[-1] + 0.5 * slope_tr * (1 + 0.5)])
        mape_damp = 100.0 * np.mean(np.abs(y_te - pred_damp_bt) / y_te)
        bt_rows.append({
            "city": city,
            "actual_w7": int(y_te[0]), "actual_w8": int(y_te[1]),
            "naive_pred_w7": round(pred_naive_bt[0], 1), "naive_pred_w8": round(pred_naive_bt[1], 1),
            "naive_mape_pct": round(mape_naive, 2),
            "linear_pred_w7": round(pred_lin_bt[0], 1), "linear_pred_w8": round(pred_lin_bt[1], 1),
            "linear_mape_pct": round(mape_lin, 2),
            "damped_pred_w7": round(pred_damp_bt[0], 1), "damped_pred_w8": round(pred_damp_bt[1], 1),
            "damped_mape_pct": round(mape_damp, 2),
        })

        # Full fit on W1–W8 to forecast W9–W12
        slope_full, int_full, _, p_sl, se_sl = stats.linregress(w, y)
        # Steady-state baseline = W5-W8 mean (post-novelty plateau)
        plateau_mean = y[4:].mean()
        w_last = y[-1]
        # Residual SD around linear fit for honest prediction band
        resid = y - (int_full + slope_full * w)
        s_err = np.sqrt(np.sum(resid ** 2) / (len(y) - 2))

        # Use city's W5–W8 weighted avg variable CM (post-novelty fee mix)
        sub_late = sub[sub["week_num"] >= 5]
        vcm_curr = np.average(sub_late["var_cm_curr"], weights=sub_late["night_orders"])
        vcm_fee25 = np.average(sub_late["var_cm_fee25"], weights=sub_late["night_orders"])

        for h, wf in enumerate([9, 10, 11, 12], start=1):
            # Base = damped linear trend anchored at W8 (damping phi=0.5 prevents indefinite crash)
            phi_sum = sum(0.5 ** k for k in range(1, h + 1))
            base = w_last + slope_full * phi_sum
            # Low = un-damped linear extrapolation (if fade continues linearly) - 0.5*s_err
            low = min(base - 1.28 * s_err * np.sqrt(1 + h / 8.0), int_full + slope_full * wf)
            # High = post-launch W5-W8 mean + 1.28*s_err (stabilization / mild recovery)
            high = max(plateau_mean, base) + 1.28 * s_err
            cm_curr_wk = base * vcm_curr - NIGHT_FIXED_PER_CITY_WEEK
            cm_fee25_wk = base * vcm_fee25 - NIGHT_FIXED_PER_CITY_WEEK  # Scenario: assumes volume holds!
            fc_rows.append({
                "city": city, "week_num": wf,
                "low_orders": round(max(0.0, low), 0),
                "base_orders": round(base, 0),
                "high_orders": round(high, 0),
                "slope_per_wk_w1_w8": round(slope_full, 2),
                "slope_p_value": round(p_sl, 4),
                "vcm_curr_w5_w8": round(vcm_curr, 2),
                "expected_cm_curr_fee_inr": round(cm_curr_wk, 0),
                "expected_cm_fee25_scenario_inr": round(cm_fee25_wk, 0),
            })

    bt_df = pd.DataFrame(bt_rows)
    fc_df = pd.DataFrame(fc_rows)
    bt_df.to_csv(BONUS_DIR / "forecast_backtest_w7_w8.csv", index=False)
    fc_df.to_csv(BONUS_DIR / "forecast_w9_w12_by_city.csv", index=False)
    wk_city.to_csv(BONUS_DIR / "weekly_night_orders_by_city.csv", index=False)

    # Network summary row for W9-W12
    fc_net = fc_df.groupby("week_num", as_index=False)[
        ["low_orders", "base_orders", "high_orders", "expected_cm_curr_fee_inr", "expected_cm_fee25_scenario_inr"]
    ].sum()
    fc_net.to_csv(BONUS_DIR / "forecast_w9_w12_network.csv", index=False)

    print("\n=== B.2 BACKTEST (FIT W1–W6, PREDICT W7–W8) ===")
    print(bt_df.to_string(index=False))
    print(f"Avg MAPE across 4 cities — Naive: {bt_df['naive_mape_pct'].mean():.2f}% | Linear: {bt_df['linear_mape_pct'].mean():.2f}% | Damped Trend: {bt_df['damped_mape_pct'].mean():.2f}%")
    print("\n=== B.2 FORECAST W9–W12 (NETWORK TOTAL) ===")
    print(fc_net.to_string(index=False))
    print("\n=== B.2 FORECAST W9–W12 (BY CITY) ===")
    print(fc_df.to_string(index=False))

    # Plot 2x2 city forecast chart
    fig, axes = plt.subplots(2, 2, figsize=(11, 6.2), sharex=True)
    fig.patch.set_facecolor("white")
    fig.suptitle("4-Week Night Order Forecast by City (Damped Trend, Low / Base / High)", fontsize=13, fontweight="bold", color="#0f172a")
    for ax, city in zip(axes.flat, CITIES):
        act = wk_city[wk_city["city"] == city].sort_values("week_num")
        fc = fc_df[fc_df["city"] == city].sort_values("week_num")
        ax.plot(act["week_num"], act["night_orders"], "o-", color="#1e3a8a", linewidth=2.2, label="Actual (W1–W8)")
        # Connect W8 to W9 smoothly
        xw = np.concatenate([[8], fc["week_num"].values])
        yb = np.concatenate([[act["night_orders"].iloc[-1]], fc["base_orders"].values])
        yl = np.concatenate([[act["night_orders"].iloc[-1]], fc["low_orders"].values])
        yh = np.concatenate([[act["night_orders"].iloc[-1]], fc["high_orders"].values])
        ax.plot(xw, yb, "s--", color="#2563eb", linewidth=2.0, label="Base (damped trend)")
        ax.fill_between(xw, yl, yh, color="#93c5fd", alpha=0.38, label="Low–High band")
        ax.axvline(8.5, color="#94a3b8", linestyle=":", linewidth=1.2)
        ax.set_title(f"{city} (slope {fc['slope_per_wk_w1_w8'].iloc[0]:+.1f}/wk, p={fc['slope_p_value'].iloc[0]:.3f})", fontsize=10, fontweight="bold", color="#1e3a8a")
        ax.grid(axis="y", linestyle="--", alpha=0.35)
        ax.set_xticks(range(1, 13))
        if ax in axes[1]:
            ax.set_xlabel("Week since launch")
        if ax in axes[:, 0]:
            ax.set_ylabel("Night orders / week")
    axes[0, 0].legend(fontsize=7.5, loc="lower left")
    fig.text(0.5, 0.01, "Method: Fit on W1–W8 post-launch weekly orders; base uses damped trend (φ=0.5). Forecast is an UNTESTED projection assuming no promo/seasonality shocks.", ha="center", fontsize=8, color="#64748b")
    plt.tight_layout(rect=[0, 0.03, 1, 0.94])
    p_fc = CHART_DIR / "night_demand_forecast.png"
    plt.savefig(p_fc, dpi=180, bbox_inches="tight")
    plt.close(fig)
    print(f"\nSaved forecast chart: {p_fc}")


if __name__ == "__main__":
    main()
