# Zippto Night Owl — Step 4: Experiment Readout (M4, 20 pts)

> **Design:** User-level randomised test (`experiment_assignment`: **42,000** users — `21,098` `free_delivery` at ₹0 night fee vs `20,902` `control` at ₹25 night fee), launched `2026-09-28 IST`, 8 weeks (`56` nights). Intent-to-treat (ITT) across all 42,000 assigned users. Reconciles exactly to Q12 (**15,754** vs **13,589** night orders).

## 1. Plain-English Verdict
**No — free delivery does NOT pay for itself, on night margin or on total margin.**
- Over 8 weeks, free delivery raised night orders/user by **+14.85%** (`+0.0966` orders/user, `p < 1e-10`), **but** it cut night variable CM/user by **−₹12.48 (−30.96%, `p < 1e-45`)** — destroying **₹2,63,248** in variable margin across the treatment arm alone!
- To break even on night variable margin (`₹40.30/user`), free delivery would need **1.0816 orders/user (+66.37% lift)** — **4.5× higher** than the observed `+14.85%`.
- Worse, the entire order lift is **novelty fade**: it dropped monotonically from **+36.57% in Week 1 (`p = 5.6e-17`)** to **−0.03% in Week 8 (`p = 0.994`)** (`−4.26 pp/week`, `p = 0.0022`). By Week 8, Zippto was giving away ₹25 on every order for **zero** incremental volume.

## 2. Randomisation & Sample-Ratio Check
| Check | Free Delivery (21,098) | Control (20,902) | Test | p-value | SMD | Status |
| :--- | :--- | :--- | :--- | ---: | ---: | :-: |
| Sample ratio (vs 50/50) | 21,098 (50.23%) | 20,902 (49.77%) | Chi-square | 0.3389 | — | PASS |
| City mix (4 cities) | BLR 7,255 · MUM 6,387 · GUR 3,729 · HYD 3,727 | BLR 7,119 · MUM 6,254 · GUR 3,798 · HYD 3,731 | Chi-square (df=3) | 0.4925 | — | PASS |
| Tenure (days since signup) | 253.62 | 256.57 | Welch t-test | **0.0088** | −0.0256 | *Tiny SMD* |
| Pre-launch orders / user | 3.4076 | 3.4141 | Welch t-test | 0.8257 | −0.0021 | PASS |
| Pre-launch day orders / user | 3.4076 | 3.4141 | Welch t-test | 0.8257 | −0.0021 | PASS |
| Pre-launch GMV / user (₹) | 1,961.78 | 1,972.91 | Welch t-test | 0.5337 | −0.0061 | PASS |
| Pre-launch AOV (₹, clustered) | 575.71 | 577.87 | Cluster ratio z | 0.1379 | — | PASS |

*Honest flag:* Tenure differs by −2.95 days (`p = 0.0088`), likely chance/subtle drift, though standardised difference is negligible (`|SMD| = 0.026 << 0.10`) and pre-launch orders/GMV/AOV are all well balanced.

## 3. Outcomes — Free Delivery vs Control (ITT)

| Outcome | Free | Control | Diff | Rel. Lift | 95% CI | Raw p | Holm p (6) |
| :--- | ---: | ---: | ---: | ---: | :--- | ---: | ---: |
| **a) Night conversion** (`≥1` order) | 21.53% | 21.18% | +0.35 pp | +1.67% | [−0.43, +1.14] pp | 0.3773 | 0.8255 |
| **b1) Night orders / assigned user** | 0.7467 | 0.6501 | +0.0966 | +14.85% | [+0.0670, +0.1262] *(Boot: [0.0679, 0.1252])* | <0.0001 | <0.0001 |
| b2) Night orders / converting user* | 3.4685 | 3.0703 | +0.3982 | +12.97% | [+0.3291, +0.4674] | <0.0001 | — |
| **c) Night AOV (₹, clustered)** | 475.54 | 474.54 | +₹0.99 | +0.21% | [−₹4.21, +₹6.19] | 0.7081 | 0.8255 |
| **d1) Night variable CM / user (₹)** | 27.82 | 40.30 | **−₹12.48** | **−30.96%** | [−₹14.16, −₹10.80] *(Boot: [−14.15, −10.79])* | <0.0001 | <0.0001 |
| d2) Night var CM after refunds (₹) | 25.71 | 38.44 | −₹12.73 | −33.13% | [−₹14.35, −₹11.12] | <0.0001 | — |
| d3) Night total CM (50/50 store cost) | −21.02 | −9.00 | −₹12.02 | — | [−₹13.70, −₹10.34] | <0.0001 | — |
| **e1) Day orders / assigned user** | 3.4539 | 3.4213 | +0.0326 | +0.95% | [−0.0260, +0.0912] | 0.2752 | 0.8255 |
| e2) Day variable CM / user (₹) | 336.55 | 331.54 | +₹5.01 | +1.51% | [−₹1.07, +₹11.09] | 0.1062 | — |
| **e3) Total (day+night) var CM (₹)** | 364.37 | 371.84 | **−₹7.47** | −2.01% | [−₹13.77, −₹1.16] | 0.0204 | **0.0814** |
| e4) Total full CM (after store cost) | 315.53 | 322.54 | −₹7.01 | −2.17% | [−₹13.31, −₹0.70] | 0.0294 | — |

*\*b2 conditions on a post-treatment outcome (converting), so it is descriptive only; ITT inference relies on b1.*
*Multiple testing note:* On total (day+night) variable CM (`e3`), raw `p = 0.0204` is pulled toward noise by un-significant day-order variance (`+₹5.01`, `p = 0.106`), so after Holm-Bonferroni correction across the 6 primary outcomes it is borderline (`p_holm = 0.0814`, Bonferroni `0.1221`). Night variable CM (`d1`), however, stays overwhelmingly negative (`p < 1e-45`).

## 4. Novelty Effect — Week by Week (Weeks 1–8)
- **W1:** +36.57% (`p = 5.6e-17`) → **W2:** +27.19% (`p = 1.3e-10`) → **W3:** +12.05% (`p = 0.0023`) → **W4:** +14.42% (`p = 0.0004`) → **W5:** +10.19% (`p = 0.011`) → **W6:** +12.51% (`p = 0.0017`) → **W7:** +7.47% (`p = 0.062`) → **W8:** **−0.03%** (`p = 0.994`).
- **Trend test:** Linear slope = **−0.00337 orders/user/week** (`−4.26 pp/week`, `p = 0.0022`, `R² = 0.825`). Paired user-level DiD (`W8 − W1`) = **−0.0291 orders/user** (`95% CI [−0.0371, −0.0210]`, `p = 1.69e-12`).
- Weekly conversion reversed by W8 (`6.92%` free vs `7.17%` control). New users dropped sharply in both arms while repeat users stabilized (~1,387 free vs ~1,397 control in W8).

## 5. Statistical Power & Minimum Detectable Effect (80%, α = 0.05)
| Metric | Control Mean (SD) | MDE (Abs) | MDE (Rel %) | Observed Diff | Above MDE? |
| :--- | :--- | ---: | ---: | ---: | :-: |
| Conversion (`≥1` night order) | 21.18% (40.86%) | 1.12 pp | 5.28% | +0.35 pp | **No** |
| Night orders / assigned user | 0.6501 (1.4579) | 0.0399 | 6.13% | +0.0966 | Yes |
| Night variable CM / user (₹) | 40.30 (98.74) | ₹2.70 | 6.70% | −₹12.48 | Yes |
| Day orders / assigned user | 3.4213 (3.0202) | 0.0826 | 2.41% | +0.0326 | **No** |

*Answer:* The conversion gap (`21.53%` vs `21.18%`, `+0.35 pp`) is **not distinguishable from noise** — it is less than one-third of our MDE (`1.12 pp`).

## 6. Validity, Integrity & Interference Checks
- **Assignment & fee integrity:** **PERFECT.** 42,000/42,000 unique users, single `assigned_at` (`2026-09-28`), 0 unassigned orders, 0 mismatched groups, 0 `free_delivery` orders charged a fee, 0 `control` orders given free delivery.
- **Promo leakage:** None. `NIGHT15` used at identical rates at night (`18.01%` free vs `18.25%` control, `p = 0.592`) and does not waive the fee; `SAVE15` identical by day (`17.91%` vs `17.87%`, `p = 0.832`).
- **City heterogeneity:** Night variable CM is strongly negative in **every city** (Bengaluru −₹12.85, Mumbai −₹12.26, Gurugram −₹10.43, Hyderabad −₹14.23; all `p ≤ 2.4e-7`). Order lifts range from +10.5% (HYD, `p = 0.056`) to +21.9% (GUR, `p = 0.00015`).
- **Interference / SUTVA:** Observed ops metrics are nearly identical across arms (`avg_deliv_min` 12.51 vs 12.52; `on_time%` 80.36% vs 80.26%; refund rate 2.70% vs 2.73%; cancel rate 4.24% vs 3.93%, `p = 0.178`). Conceptual risk remains because both arms share the same 16 dark stores and rider pool.
- **Horizon caveat:** Only 8 weeks observed; long-run habit (or post-removal churn if free delivery is turned off) is unproven — though Week 8 parity (`−0.03%`) strongly weakens the habit thesis.

*CSVs:* `outputs/experiment/*.csv` | *SQL:* `sql/exp_01_user_outcomes.sql`, `sql/exp_02_weekly_novelty.sql` | *Code:* `src/experiment_readout.py`.
