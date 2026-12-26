"""
Zippto Night Owl — Step 4: Experiment Readout (M4, 20 pts)
Unit of analysis: all 42,000 assigned users in experiment_assignment (ITT).
"""

from pathlib import Path
import sqlite3
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "outputs" / "data_cleaned" / "zippto.db"
SQL_DIR = ROOT / "sql"
OUT_DIR = ROOT / "outputs"
EXP_DIR = OUT_DIR / "experiment"
EXP_DIR.mkdir(parents=True, exist_ok=True)

RNG = np.random.default_rng(42)
TOTAL_NIGHT_FC = 2300.0 * 16 * 56  # Rs 2,060,800


def welch_diff(x_t, x_c):
    """Welch two-sample difference (treat - control), 95% CI, p-value, SMD."""
    x_t = np.asarray(x_t, dtype=float)
    x_c = np.asarray(x_c, dtype=float)
    n_t, n_c = len(x_t), len(x_c)
    m_t, m_c = x_t.mean(), x_c.mean()
    v_t, v_c = x_t.var(ddof=1), x_c.var(ddof=1)
    diff = m_t - m_c
    se = np.sqrt(v_t / n_t + v_c / n_c)
    df = (v_t / n_t + v_c / n_c) ** 2 / (
        (v_t / n_t) ** 2 / (n_t - 1) + (v_c / n_c) ** 2 / (n_c - 1)
    )
    t_stat = diff / se if se > 0 else 0.0
    p_val = 2 * stats.t.sf(abs(t_stat), df)
    t_crit = stats.t.ppf(0.975, df)
    ci_lo, ci_hi = diff - t_crit * se, diff + t_crit * se
    pooled_sd = np.sqrt(((n_t - 1) * v_t + (n_c - 1) * v_c) / (n_t + n_c - 2))
    smd = diff / pooled_sd if pooled_sd > 0 else 0.0
    rel_lift = (diff / m_c * 100.0) if m_c != 0 else np.nan
    return {
        "mean_free": m_t,
        "mean_control": m_c,
        "diff": diff,
        "rel_lift_pct": rel_lift,
        "se": se,
        "ci_lo": ci_lo,
        "ci_hi": ci_hi,
        "stat": t_stat,
        "p_value": p_val,
        "smd": smd,
    }


def prop_z_test(k_t, n_t, k_c, n_c):
    """Two-proportion z-test (unpooled SE for CI, pooled SE for z/p)."""
    p_t, p_c = k_t / n_t, k_c / n_c
    diff = p_t - p_c
    p_pool = (k_t + k_c) / (n_t + n_c)
    se_pool = np.sqrt(p_pool * (1 - p_pool) * (1 / n_t + 1 / n_c))
    z_stat = diff / se_pool
    p_val = 2 * stats.norm.sf(abs(z_stat))
    se_wald = np.sqrt(p_t * (1 - p_t) / n_t + p_c * (1 - p_c) / n_c)
    ci_lo, ci_hi = diff - 1.96 * se_wald, diff + 1.96 * se_wald
    return {
        "mean_free": p_t,
        "mean_control": p_c,
        "diff": diff,
        "rel_lift_pct": (p_t / p_c - 1.0) * 100.0,
        "se": se_wald,
        "ci_lo": ci_lo,
        "ci_hi": ci_hi,
        "stat": z_stat,
        "p_value": p_val,
    }


def bootstrap_diff_ci(x_t, x_c, n_boot=2000):
    """Non-parametric percentile bootstrap 95% CI for mean(x_t) - mean(x_c)."""
    x_t = np.asarray(x_t, dtype=float)
    x_c = np.asarray(x_c, dtype=float)
    n_t, n_c = len(x_t), len(x_c)
    # Vectorized in chunks to stay fast and memory-light
    diffs = np.empty(n_boot)
    chunk = 200
    for start in range(0, n_boot, chunk):
        end = min(start + chunk, n_boot)
        b = end - start
        mt = x_t[RNG.integers(0, n_t, size=(b, n_t))].mean(axis=1)
        mc = x_c[RNG.integers(0, n_c, size=(b, n_c))].mean(axis=1)
        diffs[start:end] = mt - mc
    return float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))


def cluster_ratio_test(sum_gmv_t, n_ord_t, sum_gmv_c, n_ord_c):
    """
    Order-level AOV clustered by user using delta-method (ratio estimator):
    mu = sum(gmv_u) / sum(ord_u). Linearized residual per user: e_u = gmv_u - mu * ord_u.
    Var(mu) = Var(e_u) * n / (sum(ord_u))^2.
    """
    def stats_one(g, n):
        g = np.asarray(g, dtype=float)
        n = np.asarray(n, dtype=float)
        mu = g.sum() / n.sum()
        e = g - mu * n
        se = np.sqrt(np.sum(e ** 2) * (len(g) / (len(g) - 1))) / n.sum()
        return mu, se

    m_t, se_t = stats_one(sum_gmv_t, n_ord_t)
    m_c, se_c = stats_one(sum_gmv_c, n_ord_c)
    diff = m_t - m_c
    se = np.sqrt(se_t ** 2 + se_c ** 2)
    z = diff / se
    p_val = 2 * stats.norm.sf(abs(z))
    return {
        "mean_free": m_t,
        "mean_control": m_c,
        "diff": diff,
        "rel_lift_pct": (m_t / m_c - 1.0) * 100.0,
        "se": se,
        "ci_lo": diff - 1.96 * se,
        "ci_hi": diff + 1.96 * se,
        "stat": z,
        "p_value": p_val,
    }


def holm_bonferroni(pvals):
    """Return Holm-Bonferroni adjusted p-values preserving original order."""
    pvals = np.asarray(pvals, dtype=float)
    m = len(pvals)
    order = np.argsort(pvals)
    adj = np.empty(m)
    running_max = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, pvals[idx] * (m - rank))
        running_max = max(running_max, val)
        adj[idx] = running_max
    return adj


def main():
    conn = sqlite3.connect(DB_PATH)

    # 1. Load user-level dataset
    users = pd.read_sql_query((SQL_DIR / "exp_01_user_outcomes.sql").read_text(), conn)
    users["converted_night"] = (users["night_orders"] > 0).astype(int)
    users["night_var_cm_after_ref"] = users["night_var_cm"] - 0.22 * users["night_refund_gmv"]
    users["total_var_cm"] = users["night_var_cm"] + users["day_var_cm"]
    # Store cost allocated equally per assigned user (same fixed Rs 2,060,800 across network -> per arm = Rs 1,030,400)
    users["fc_share_equal_arm"] = np.where(
        users["experiment_group"] == "free_delivery",
        (TOTAL_NIGHT_FC / 2.0) / (users["experiment_group"] == "free_delivery").sum(),
        (TOTAL_NIGHT_FC / 2.0) / (users["experiment_group"] == "control").sum(),
    )
    users["night_total_cm"] = users["night_var_cm"] - users["fc_share_equal_arm"]
    users["total_cm_all"] = users["total_var_cm"] - users["fc_share_equal_arm"]

    free = users[users["experiment_group"] == "free_delivery"]
    ctrl = users[users["experiment_group"] == "control"]
    n_f, n_c = len(free), len(ctrl)

    # Reconcile to Q12!
    assert free["night_orders"].sum() == 15754, f"Expected 15754, got {free['night_orders'].sum()}"
    assert ctrl["night_orders"].sum() == 13589, f"Expected 13589, got {ctrl['night_orders'].sum()}"
    assert n_f == 21098 and n_c == 20902, f"Unexpected arm sizes: {n_f}, {n_c}"
    print("OK — Reconciled to Q12: free_delivery=15,754 orders (21,098 users), control=13,589 orders (20,902 users)")

    # ------------------------------------------------------------------
    # 1. RANDOMISATION & SRM CHECK
    # ------------------------------------------------------------------
    srm_stat, srm_p = stats.chisquare([n_f, n_c], f_exp=[21000, 21000])
    city_ct = pd.crosstab(users["city"], users["experiment_group"])
    chi2_city, p_city, dof_city, _ = stats.chi2_contingency(city_ct)

    rand_rows = [
        {
            "check": "Sample Ratio (SRM: 21,098 vs 20,902)",
            "free_val": f"{n_f:,} ({100*n_f/(n_f+n_c):.2f}%)",
            "control_val": f"{n_c:,} ({100*n_c/(n_f+n_c):.2f}%)",
            "test": "Chi-square vs 50/50",
            "stat": round(srm_stat, 4),
            "p_value": round(srm_p, 4),
            "smd": np.nan,
            "balanced": "PASS" if srm_p > 0.05 else "FAIL",
        },
        {
            "check": "City mix (4 cities)",
            "free_val": str(city_ct["free_delivery"].to_dict()),
            "control_val": str(city_ct["control"].to_dict()),
            "test": f"Chi-square (df={dof_city})",
            "stat": round(chi2_city, 4),
            "p_value": round(p_city, 4),
            "smd": np.nan,
            "balanced": "PASS" if p_city > 0.05 else "FAIL",
        },
    ]

    # Numeric covariates
    for label, col, subset_nonzero in [
        ("Tenure (days since signup as of Sep 28)", "tenure_days", False),
        ("Pre-launch orders per assigned user", "pre_orders", False),
        ("Pre-launch day orders per assigned user", "pre_day_orders", False),
        ("Pre-launch GMV per assigned user (Rs)", "pre_gmv", False),
    ]:
        res = welch_diff(free[col], ctrl[col])
        rand_rows.append(
            {
                "check": label,
                "free_val": f"{res['mean_free']:.4f}",
                "control_val": f"{res['mean_control']:.4f}",
                "test": "Welch t-test",
                "stat": round(res["stat"], 4),
                "p_value": round(res["p_value"], 4),
                "smd": round(res["smd"], 4),
                "balanced": "PASS" if res["p_value"] > 0.05 and abs(res["smd"]) < 0.05 else "CHECK",
            }
        )
    # Pre-launch AOV (order-level clustered by user)
    pre_f = free[free["pre_orders"] > 0]
    pre_c = ctrl[ctrl["pre_orders"] > 0]
    res_pre_aov = cluster_ratio_test(pre_f["pre_gmv"], pre_f["pre_orders"], pre_c["pre_gmv"], pre_c["pre_orders"])
    rand_rows.append(
        {
            "check": "Pre-launch AOV (Rs, clustered by user)",
            "free_val": f"{res_pre_aov['mean_free']:.2f}",
            "control_val": f"{res_pre_aov['mean_control']:.2f}",
            "test": "Cluster ratio z-test",
            "stat": round(res_pre_aov["stat"], 4),
            "p_value": round(res_pre_aov["p_value"], 4),
            "smd": np.nan,
            "balanced": "PASS" if res_pre_aov["p_value"] > 0.05 else "CHECK",
        }
    )
    rand_df = pd.DataFrame(rand_rows)
    rand_df.to_csv(EXP_DIR / "randomisation_check.csv", index=False)

    # ------------------------------------------------------------------
    # 2. PRIMARY & SECONDARY OUTCOMES
    # ------------------------------------------------------------------
    outcomes = []

    # (a) Conversion
    r_conv = prop_z_test(free["converted_night"].sum(), n_f, ctrl["converted_night"].sum(), n_c)
    outcomes.append({
        "outcome": "a) Night conversion (% users >=1 order)",
        "primary_family": True,
        "test": "Two-proportion z-test",
        **{k: round(v, 6) for k, v in r_conv.items()},
        "boot_ci_lo": np.nan, "boot_ci_hi": np.nan,
    })

    # (b1) Night orders per assigned user (Welch + Bootstrap CI)
    r_freq = welch_diff(free["night_orders"], ctrl["night_orders"])
    b_lo, b_hi = bootstrap_diff_ci(free["night_orders"], ctrl["night_orders"], n_boot=2000)
    outcomes.append({
        "outcome": "b1) Night orders per assigned user",
        "primary_family": True,
        "test": "Welch t-test + 2k bootstrap",
        **{k: round(v, 6) for k, v in r_freq.items() if k != "smd"},
        "boot_ci_lo": round(b_lo, 6), "boot_ci_hi": round(b_hi, 6),
    })

    # (b2) Night orders per converting user (note: conditional / selection caveat!)
    f_buy = free[free["converted_night"] == 1]
    c_buy = ctrl[ctrl["converted_night"] == 1]
    r_freq_buy = welch_diff(f_buy["night_orders"], c_buy["night_orders"])
    outcomes.append({
        "outcome": "b2) Night orders per converting user*",
        "primary_family": False,
        "test": "Welch t-test (cond. on buying)",
        **{k: round(v, 6) for k, v in r_freq_buy.items() if k != "smd"},
        "boot_ci_lo": np.nan, "boot_ci_hi": np.nan,
    })

    # (c) AOV of night orders (clustered by user)
    r_aov = cluster_ratio_test(f_buy["night_gmv"], f_buy["night_orders"], c_buy["night_gmv"], c_buy["night_orders"])
    outcomes.append({
        "outcome": "c) Night AOV (Rs, clustered by user)",
        "primary_family": True,
        "test": "Cluster ratio z-test",
        **{k: round(v, 6) for k, v in r_aov.items()},
        "boot_ci_lo": np.nan, "boot_ci_hi": np.nan,
    })

    # (d1) Night variable CM per assigned user (excl. fixed store cost, incl. lost Rs 25 fee!)
    r_nvcm = welch_diff(free["night_var_cm"], ctrl["night_var_cm"])
    b_lo_v, b_hi_v = bootstrap_diff_ci(free["night_var_cm"], ctrl["night_var_cm"], n_boot=2000)
    outcomes.append({
        "outcome": "d1) Night variable CM per assigned user (Rs)",
        "primary_family": True,
        "test": "Welch t-test + 2k bootstrap",
        **{k: round(v, 6) for k, v in r_nvcm.items() if k != "smd"},
        "boot_ci_lo": round(b_lo_v, 6), "boot_ci_hi": round(b_hi_v, 6),
    })

    # (d2) Night variable CM after refunds (22% lost GP)
    r_nvcm_ref = welch_diff(free["night_var_cm_after_ref"], ctrl["night_var_cm_after_ref"])
    outcomes.append({
        "outcome": "d2) Night variable CM after refunds per user (Rs)",
        "primary_family": False,
        "test": "Welch t-test",
        **{k: round(v, 6) for k, v in r_nvcm_ref.items() if k != "smd"},
        "boot_ci_lo": np.nan, "boot_ci_hi": np.nan,
    })

    # (d3) Night total CM per assigned user (incl. 50/50 allocated store cost)
    r_ntcm = welch_diff(free["night_total_cm"], ctrl["night_total_cm"])
    outcomes.append({
        "outcome": "d3) Night total CM per user (after store cost, Rs)",
        "primary_family": False,
        "test": "Welch t-test (50/50 fc split)",
        **{k: round(v, 6) for k, v in r_ntcm.items() if k != "smd"},
        "boot_ci_lo": np.nan, "boot_ci_hi": np.nan,
    })

    # (e1) Day orders per assigned user (cannibalisation vs halo)
    r_day = welch_diff(free["day_orders"], ctrl["day_orders"])
    outcomes.append({
        "outcome": "e1) Day orders per assigned user",
        "primary_family": True,
        "test": "Welch t-test",
        **{k: round(v, 6) for k, v in r_day.items() if k != "smd"},
        "boot_ci_lo": np.nan, "boot_ci_hi": np.nan,
    })

    # (e2) Day variable CM per assigned user
    r_day_cm = welch_diff(free["day_var_cm"], ctrl["day_var_cm"])
    outcomes.append({
        "outcome": "e2) Day variable CM per assigned user (Rs)",
        "primary_family": False,
        "test": "Welch t-test",
        **{k: round(v, 6) for k, v in r_day_cm.items() if k != "smd"},
        "boot_ci_lo": np.nan, "boot_ci_hi": np.nan,
    })

    # (e3) Total (day + night) variable CM per assigned user
    r_tot_vcm = welch_diff(free["total_var_cm"], ctrl["total_var_cm"])
    outcomes.append({
        "outcome": "e3) Total (day+night) var CM per user (Rs)",
        "primary_family": True,
        "test": "Welch t-test",
        **{k: round(v, 6) for k, v in r_tot_vcm.items() if k != "smd"},
        "boot_ci_lo": np.nan, "boot_ci_hi": np.nan,
    })

    # (e4) Total (day + night) full CM per assigned user (after store cost)
    r_tot_cm = welch_diff(free["total_cm_all"], ctrl["total_cm_all"])
    outcomes.append({
        "outcome": "e4) Total (day+night) full CM per user (Rs)",
        "primary_family": False,
        "test": "Welch t-test (50/50 fc split)",
        **{k: round(v, 6) for k, v in r_tot_cm.items() if k != "smd"},
        "boot_ci_lo": np.nan, "boot_ci_hi": np.nan,
    })

    out_df = pd.DataFrame(outcomes)
    # Multiple testing adjustment across the 6 primary-family outcomes
    pmask = out_df["primary_family"]
    out_df["p_bonferroni_6"] = np.nan
    out_df["p_holm_6"] = np.nan
    out_df.loc[pmask, "p_bonferroni_6"] = np.minimum(1.0, out_df.loc[pmask, "p_value"] * pmask.sum())
    out_df.loc[pmask, "p_holm_6"] = holm_bonferroni(out_df.loc[pmask, "p_value"].values)
    out_df.to_csv(EXP_DIR / "outcomes_summary.csv", index=False)

    # ------------------------------------------------------------------
    # 3. NOVELTY EFFECT (WEEK BY WEEK, WEEKS 1–8)
    # ------------------------------------------------------------------
    wk_user = pd.read_sql_query(
        """
        SELECT ea.customer_id, ea.experiment_group, w.week_num,
               COALESCE(cnt.n_orders, 0) AS night_orders
        FROM experiment_assignment ea
        CROSS JOIN (SELECT 1 AS week_num UNION SELECT 2 UNION SELECT 3 UNION SELECT 4
                    UNION SELECT 5 UNION SELECT 6 UNION SELECT 7 UNION SELECT 8) w
        LEFT JOIN (
            SELECT customer_id, launch_week_num AS week_num, COUNT(*) AS n_orders
            FROM orders_delivered
            WHERE since_launch = 1 AND is_night = 1
            GROUP BY customer_id, launch_week_num
        ) cnt ON ea.customer_id = cnt.customer_id AND w.week_num = cnt.week_num
        """,
        conn,
    )
    wk_nov_sql = pd.read_sql_query((SQL_DIR / "exp_02_weekly_novelty.sql").read_text(), conn)
    wk_rows = []
    for w in range(1, 9):
        wf = wk_user[(wk_user["week_num"] == w) & (wk_user["experiment_group"] == "free_delivery")]["night_orders"]
        wc = wk_user[(wk_user["week_num"] == w) & (wk_user["experiment_group"] == "control")]["night_orders"]
        r = welch_diff(wf, wc)
        cf = (wf > 0).mean() * 100.0
        cc = (wc > 0).mean() * 100.0
        nf_row = wk_nov_sql[(wk_nov_sql["week_num"] == w) & (wk_nov_sql["experiment_group"] == "free_delivery")].iloc[0]
        nc_row = wk_nov_sql[(wk_nov_sql["week_num"] == w) & (wk_nov_sql["experiment_group"] == "control")].iloc[0]
        wk_rows.append(
            {
                "week_num": w,
                "orders_free": int(wf.sum()),
                "orders_control": int(wc.sum()),
                "orders_per_user_free": round(r["mean_free"], 5),
                "orders_per_user_control": round(r["mean_control"], 5),
                "abs_lift": round(r["diff"], 5),
                "ci_lo": round(r["ci_lo"], 5),
                "ci_hi": round(r["ci_hi"], 5),
                "rel_lift_pct": round(r["rel_lift_pct"], 2),
                "p_value": r["p_value"],
                "conv_pct_free": round(cf, 2),
                "conv_pct_control": round(cc, 2),
                "new_users_free": int(nf_row["new_night_users"]),
                "repeat_users_free": int(nf_row["repeat_night_users"]),
                "new_users_control": int(nc_row["new_night_users"]),
                "repeat_users_control": int(nc_row["repeat_night_users"]),
            }
        )
    wk_df = pd.DataFrame(wk_rows)
    wk_df.to_csv(EXP_DIR / "weekly_novelty.csv", index=False)

    # Trend test 1: OLS/WLS of weekly abs_lift on week_num
    slope_abs, intercept_abs, r_val, p_trend_abs, se_slope = stats.linregress(wk_df["week_num"], wk_df["abs_lift"])
    slope_rel, _, _, p_trend_rel, _ = stats.linregress(wk_df["week_num"], wk_df["rel_lift_pct"])
    # Trend test 2: Exact paired user-level difference (Week 8 - Week 1) between arms
    piv_w = wk_user[wk_user["week_num"].isin([1, 8])].pivot(index=["customer_id", "experiment_group"], columns="week_num", values="night_orders").reset_index()
    piv_w["delta_w8_minus_w1"] = piv_w[8] - piv_w[1]
    fade_test = welch_diff(
        piv_w.loc[piv_w["experiment_group"] == "free_delivery", "delta_w8_minus_w1"],
        piv_w.loc[piv_w["experiment_group"] == "control", "delta_w8_minus_w1"],
    )
    # Also W1 vs W8 lift directly
    w1_vs_w8 = {
        "slope_abs_lift_per_week": slope_abs,
        "slope_abs_se": se_slope,
        "slope_abs_p": p_trend_abs,
        "r_squared_abs": r_val ** 2,
        "slope_rel_pct_per_week": slope_rel,
        "slope_rel_p": p_trend_rel,
        "did_w8_minus_w1_diff": fade_test["diff"],
        "did_w8_minus_w1_ci_lo": fade_test["ci_lo"],
        "did_w8_minus_w1_ci_hi": fade_test["ci_hi"],
        "did_w8_minus_w1_p": fade_test["p_value"],
    }
    pd.DataFrame([w1_vs_w8]).to_csv(EXP_DIR / "novelty_trend_test.csv", index=False)

    # ------------------------------------------------------------------
    # 4. POWER / MINIMUM DETECTABLE EFFECT (80% power, alpha = 0.05 two-sided)
    # ------------------------------------------------------------------
    z_sum = stats.norm.ppf(0.975) + stats.norm.ppf(0.80)  # 2.8016
    power_rows = []
    for label, col, is_prop in [
        ("Conversion (% >=1 night order)", "converted_night", True),
        ("Night orders / assigned user", "night_orders", False),
        ("Night variable CM / user (Rs)", "night_var_cm", False),
        ("Day orders / assigned user", "day_orders", False),
    ]:
        s_c = ctrl[col].std(ddof=1)
        m_c = ctrl[col].mean()
        se_approx = s_c * np.sqrt(1 / n_f + 1 / n_c)
        mde_abs = z_sum * se_approx
        mde_rel = 100.0 * mde_abs / m_c
        obs_diff = free[col].mean() - m_c
        # Achieved post-hoc power only for context (flag clearly)
        power_rows.append(
            {
                "metric": label,
                "control_mean": round(m_c, 4),
                "control_sd": round(s_c, 4),
                "mde_abs_80pct": round(mde_abs, 4),
                "mde_rel_pct_80pct": round(mde_rel, 2),
                "observed_diff": round(obs_diff, 4),
                "above_mde": abs(obs_diff) >= mde_abs,
            }
        )
    power_df = pd.DataFrame(power_rows)
    power_df.to_csv(EXP_DIR / "power_mde.csv", index=False)

    # ------------------------------------------------------------------
    # 5. VALIDITY, INTEGRITY, HETEROGENEITY & INTERFERENCE CHECKS
    # ------------------------------------------------------------------
    # Promo-code & delivery_fee check on orders_delivered
    promo_fee = pd.read_sql_query(
        """
        SELECT day_part, experiment_group, COALESCE(promo_code, 'NONE') AS promo_code,
               delivery_fee, COUNT(*) AS orders
        FROM orders_delivered
        WHERE since_launch = 1
        GROUP BY day_part, experiment_group, promo_code, delivery_fee
        ORDER BY day_part DESC, experiment_group DESC, promo_code, delivery_fee
        """,
        conn,
    )
    promo_fee.to_csv(EXP_DIR / "integrity_promo_fee.csv", index=False)

    # Assignment integrity
    int_check = pd.read_sql_query(
        """
        SELECT
            (SELECT COUNT(*) FROM experiment_assignment) AS exp_rows,
            (SELECT COUNT(DISTINCT customer_id) FROM experiment_assignment) AS exp_distinct_users,
            (SELECT COUNT(DISTINCT assigned_at) FROM experiment_assignment) AS distinct_assigned_dates,
            (SELECT COUNT(*) FROM orders_delivered o LEFT JOIN experiment_assignment ea ON o.customer_id = ea.customer_id WHERE ea.customer_id IS NULL) AS unassigned_delivered_orders,
            (SELECT COUNT(*) FROM orders_delivered o JOIN experiment_assignment ea ON o.customer_id = ea.customer_id WHERE o.experiment_group != ea.experiment_group) AS mismatched_group_orders,
            (SELECT COUNT(*) FROM orders_delivered WHERE since_launch = 1 AND is_night = 1 AND experiment_group = 'free_delivery' AND delivery_fee != 0.0) AS free_grp_charged_fee,
            (SELECT COUNT(*) FROM orders_delivered WHERE since_launch = 1 AND is_night = 1 AND experiment_group = 'control' AND delivery_fee != 25.0) AS ctrl_grp_wrong_fee
        """,
        conn,
    )
    int_check.to_csv(EXP_DIR / "integrity_assignment.csv", index=False)

    # Heterogeneity by city
    city_rows = []
    for city in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
        sf = free[free["city"] == city]
        sc = ctrl[ctrl["city"] == city]
        rf = welch_diff(sf["night_orders"], sc["night_orders"])
        rcm = welch_diff(sf["night_var_cm"], sc["night_var_cm"])
        rcnv = prop_z_test(sf["converted_night"].sum(), len(sf), sc["converted_night"].sum(), len(sc))
        city_rows.append(
            {
                "city": city,
                "n_free": len(sf),
                "n_control": len(sc),
                "conv_free_pct": round(100 * rcnv["mean_free"], 2),
                "conv_ctrl_pct": round(100 * rcnv["mean_control"], 2),
                "conv_p": round(rcnv["p_value"], 4),
                "orders_free": round(rf["mean_free"], 4),
                "orders_ctrl": round(rf["mean_control"], 4),
                "orders_lift_pct": round(rf["rel_lift_pct"], 2),
                "orders_p": rf["p_value"],
                "var_cm_diff_inr": round(rcm["diff"], 2),
                "var_cm_p": rcm["p_value"],
            }
        )
    city_het_df = pd.DataFrame(city_rows)
    city_het_df.to_csv(EXP_DIR / "heterogeneity_by_city.csv", index=False)

    # Interference / operational metrics by group (delivery time, on-time %, refund rate, cancellation rate)
    op_deliv = pd.read_sql_query(
        """
        SELECT experiment_group,
               COUNT(*) AS night_orders,
               AVG(delivered_minutes) AS avg_deliv_min,
               AVG(on_time) * 100.0 AS on_time_pct,
               SUM(refund_gmv) / SUM(gmv) * 100.0 AS refund_rate_gmv_pct
        FROM orders_delivered
        WHERE since_launch = 1 AND is_night = 1
        GROUP BY experiment_group
        """,
        conn,
    )
    cancel_grp = pd.read_sql_query(
        """
        SELECT ea.experiment_group, COUNT(*) AS cancelled_night_orders
        FROM cancelled_orders co
        JOIN experiment_assignment ea ON co.customer_id = ea.customer_id
        WHERE co.created_at_ist >= '2026-09-28 00:00:00'
          AND CAST(strftime('%H', co.created_at_ist) AS INTEGER) BETWEEN 0 AND 3
        GROUP BY ea.experiment_group
        """,
        conn,
    )
    op_check = op_deliv.merge(cancel_grp, on="experiment_group", how="left")
    op_check["cancel_rate_pct"] = (
        100.0 * op_check["cancelled_night_orders"] / (op_check["night_orders"] + op_check["cancelled_night_orders"])
    )
    op_check.to_csv(EXP_DIR / "interference_ops_check.csv", index=False)

    # Break-even extra orders math for free_delivery vs control
    vcm_free_ord = free["night_var_cm"].sum() / free["night_orders"].sum()
    vcm_ctrl_ord = ctrl["night_var_cm"].sum() / ctrl["night_orders"].sum()
    ord_ctrl_u = ctrl["night_orders"].mean()
    # To match control's var CM/user (ord_ctrl_u * vcm_ctrl_ord), free_delivery needs:
    be_orders_free_u = (ord_ctrl_u * vcm_ctrl_ord) / vcm_free_ord
    be_lift_needed = (be_orders_free_u / ord_ctrl_u - 1.0) * 100.0
    print("\n--- BREAK-EVEN FREE DELIVERY LIFT ---")
    print(f"Control var CM/order = Rs {vcm_ctrl_ord:.2f} | Free var CM/order = Rs {vcm_free_ord:.2f}")
    print(f"To match control var CM/user (Rs {ord_ctrl_u * vcm_ctrl_ord:.2f}), free_delivery needs {be_orders_free_u:.4f} orders/user (+{be_lift_needed:.2f}% lift vs actual +{r_freq['rel_lift_pct']:.2f}%)")

    conn.close()

    print("\n=== 1. RANDOMISATION CHECK ===")
    print(rand_df.to_string(index=False))
    print("\n=== 2. OUTCOMES SUMMARY ===")
    print(out_df[["outcome", "mean_free", "mean_control", "diff", "rel_lift_pct", "ci_lo", "ci_hi", "p_value", "p_holm_6", "p_bonferroni_6"]].to_string(index=False))
    print(f"\nBootstrap 95% CI — night orders/user: [{b_lo:.5f}, {b_hi:.5f}]")
    print(f"Bootstrap 95% CI — night var CM/user: [{b_lo_v:.2f}, {b_hi_v:.2f}]")
    print("\n=== 3. WEEKLY NOVELTY ===")
    print(wk_df.to_string(index=False))
    print("\nNovelty Trend Test:", w1_vs_w8)
    print("\n=== 4. POWER / MDE (80%, alpha=0.05) ===")
    print(power_df.to_string(index=False))
    print("\n=== 5a. PROMO & FEE INTEGRITY ===")
    print(promo_fee.to_string(index=False))
    print("\n=== 5b. ASSIGNMENT INTEGRITY ===")
    print(int_check.to_string(index=False))
    print("\n=== 5c. CITY HETEROGENEITY ===")
    print(city_het_df.to_string(index=False))
    print("\n=== 5d. INTERFERENCE / OPS CHECK ===")
    print(op_check.to_string(index=False))


if __name__ == "__main__":
    main()
