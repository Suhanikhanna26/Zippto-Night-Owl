# Zippto "Night Owl" Case Study — Full Analysis Report

**Author:** Data Analyst Candidate  
**Date:** 25 December 2026  
**Dataset:** Zippto Night Owl v1.1 (340,249 raw order rows · 16 weeks: 3 Aug – 22 Nov 2026 IST · 4 cities · 42,000 experiment users)  
**Interactive Dashboard (Live, Public, No Login):** https://zippto-night-owl-vercelsite.vercel.app/ *(Vercel zero-lag edition; Streamlit source in `dashboard/app.py`)*  
**Public Report PDF:** https://github.com/Suhanikhanna26/Zippto-Night-Owl/blob/main/outputs/report.pdf

---

## 1. Executive Summary

Eight weeks ago, Zippto launched midnight-to-4 AM delivery across four cities (Bengaluru, Mumbai, Gurugram, Hyderabad) and ran a randomised free-delivery experiment waiving the ₹25 night fee for half of all users. The CFO asked whether night orders burn cash; Growth argued they build a habit. I audited and cleaned 340,249 raw rows into 316,981 delivered orders, verified all 12 business questions independently in both Python and SQLite, modelled unit economics and break-even thresholds, evaluated the 42,000-user experiment with confidence intervals and novelty checks, and built a live Streamlit dashboard reconciled to exact SQL totals.

**The answer:** Both sides are partly right, and the net verdict is clear. **Night orders earn +₹48.71 per order before fixed store cost**, so the delivery model itself is not broken. However, after covering the fixed ₹2,300 per store per night (₹20.61 lakh over 8 weeks), **night loses −₹21.52 per order (−₹6,31,513 total)** because average volume is 32.8 orders per store-night against a ~47.2 break-even requirement. Meanwhile, **free delivery does not pay for itself**: it lifted 8-week cumulative night orders by +14.85% per user, but destroyed **−₹12.48 per user** in night variable margin (95% CI: −₹14.16 to −₹10.80; −₹2,63,248 across the free arm). Worse, the lift **faded from +36.6% in Week 1 to −0.03% in Week 8** (p = 0.99), with no significant change in conversion (21.53% vs 21.18%, p = 0.38).

**The decision:** End broad free night delivery and restore the ₹25 fee via a staged step-back with a holdout group. Keep night delivery open in **Bengaluru** (−₹1.77/order) and **Mumbai** (−₹9.41/order) while improving density and rider efficiency. Pause expansion in **Gurugram** (−₹50.65/order) and **Hyderabad** (−₹52.14/order), which drive 84% of night losses, and run live 4-week pilots on leaner operations (shorter hours or fewer hubs) before assuming any cost savings.

---

## 2. Data Quality & Cleaning (M1)

Before answering any business question, I audited `orders.csv` (340,249 raw rows) alongside `customers.csv` (42,000), `stores.csv` (28; 16 night-enabled), `riders.csv` (240), `experiment_assignment.csv` (42,000), `cost_sheet.json`, and `cost_rider_by_hour.csv`. All cleaning rules live deterministically in `src/clean.py`, which produces cleaned extracts and a SQLite database (`outputs/data_cleaned/zippto.db`).

| Issue | Rows Affected | Fix Applied | Count Before | Count After |
| :--- | ---: | :--- | ---: | ---: |
| Mixed UTC & IST timestamps (`legacy_pos`, ends in `'Z'`) | 102,224 | Parsed trailing `'Z'` (100% `legacy_pos`) as UTC and added +05:30 to convert to IST | 340,249 | 340,249 |
| Non-standard city spellings (13 raw variants incl. trailing spaces) | 102,359 | Applied `strip().lower()` and mapped to 4 canonical names (0 unmapped) | 340,249 | 340,249 |
| Duplicate `order_id`s (all pairs of 2; identical after UTC→IST & city fix) | 3,702 | Kept 1 copy per `order_id`, preferring `app` (`app+app`: 1,845; `app+legacy_pos`: 1,547; `legacy_pos+legacy_pos`: 310) | 340,249 | 336,547 |
| Test orders (`C_TEST_QA`, `is_test=True`, ₹1.00 GMV) | 900 *(917 raw)* | Removed all QA test rows (17 already removed during deduplication) | 336,547 | 335,647 |
| Refunds stored as negative rows (`-R`, `status='REFUNDED'`) | 10,005 *(10,128 raw)* | Separated into `refunds_clean` linked via `parent_order_id` (123 dupes removed earlier) | 335,647 | 325,642 |
| Cancelled orders (`status='CANCELLED'`, null `delivered_minutes`) | 8,661 *(8,793 raw)* | Moved to `cancelled_orders`; excluded from delivered-only metrics (132 dupes removed earlier) | 325,642 | **316,981** |
| Orphan / over-100% refunds | 0 | Verified all 10,005 refunds link to a `DELIVERED` parent (ratio 20%–100%, mean 60.0%) | 316,981 | 316,981 |
| Refunds crossing launch or night/day boundary (6h lag) | 4,303 | Always join refunds by `parent_order_id`, not refund timestamp (33 pre-launch orders refunded post-launch) | 316,981 | 316,981 |
| Store / rider / customer city mismatches | 0 | Verified 0 mismatches across all three dimension tables | 316,981 | 316,981 |
| Null `delivered_minutes` on `DELIVERED` orders | 0 | Confirmed nulls exist only on `CANCELLED` (8,661) and `REFUNDED` (10,005) deduped rows | 316,981 | 316,981 |
| Night orders from non-night stores or pre-launch | 0 | Verified all 29,343 night orders are post-launch and from the 16 `night_enabled` stores | 316,981 | 316,981 |

**Key subtle findings:**
- **13 city spellings:** Bengaluru (`'Bengaluru'`, `'bengaluru '`, `'Bangalore'`, `'BLR'`), Mumbai (`'Mumbai'`, `'Bombay'`, `'mumbai'`), Gurugram (`'Gurugram'`, `'Gurgaon'`, `'gurugram'`), Hyderabad (`'Hyderabad'`, `'hyderabad '`, `'Hyd'`). Notice the trailing spaces on `'bengaluru '` (11,624 rows) and `'hyderabad '` (9,041 rows).
- **Duplicate nuances:** Not all duplicate pairs were `app + legacy_pos` (1,547); there were also `app + app` (1,845) and `legacy_pos + legacy_pos` (310). Crucially, 1,794 pairs differed in raw city spelling, but after UTC→IST conversion and city normalisation, every single pair had **0.0 seconds** timestamp difference and zero differences across economic, status, or dimension fields.
- **The 6-hour refund lag (why `parent_order_id` matters):** Every refund row is logged **exactly 6.0 hours** after its parent order. Filtering refunds by their own `created_at_ist` timestamp instead of joining on `parent_order_id` misclassifies **4,303** refunds across the night/day boundary (for instance, a 01:00 IST night order refunded at 07:00 IST gets counted as a day refund!) and wrongly pulls **33** pre-launch orders into the post-launch period. It also creates 36 refund rows dated `2026-11-23` after the final delivered order on `2026-11-22 23:59:33 IST`.

---

## 3. The 12 Business Questions (M3)

I implemented all 12 questions independently in SQLite (`sql/q01.sql` … `sql/q12.sql`) directly against core tables—using a recursive 56-night calendar spine for store fixed cost, joining `refunds_clean` by `parent_order_id`, and querying `orders_raw` for Q10 and Q11. **All 12 match my Python first-pass answers exactly (0 mismatches).**

| Q | Question | Answer | SQL File | Key Logic |
| :- | :--- | :--- | :--- | :--- |
| Q1 | Delivered orders after cleaning (16 weeks) | **316,981** | `sql/q01.sql` | `COUNT(*)` on `orders_delivered` (`2026-08-03` to `2026-11-22 IST`) |
| Q2 | Net GMV by city since launch (ranked) | **Bengaluru (₹3.21 cr) > Mumbai (₹2.92 cr) > Gurugram (₹1.70 cr) > Hyderabad (₹1.68 cr)** | `sql/q02.sql` | `LEFT JOIN` aggregated refunds by `parent_order_id`; `SUM(gmv - refund)` |
| Q3 | Night order share since launch (%) | **16.89%** (29,343 / 173,726) | `sql/q03.sql` | Hour IST `BETWEEN 0 AND 3` divided by all post-launch orders |
| Q4 | AOV (gross GMV) since launch | **Night ₹475.08 \| Day ₹575.30** | `sql/q04.sql` | `AVG(gmv)` grouped by night (`00–03`) vs day (`06–23`) |
| Q5 | On-time % since launch | **Night 80.31% \| Day 66.58%** | `sql/q05.sql` | `delivered_minutes <= promised_minutes` *(note 15 vs 10 min SLA)* |
| Q6 | Contribution margin / order since launch | **Night −₹21.52 \| Day +₹97.17** | `sql/q06.sql` | `0.22×(GMV−disc)+fee−rider−7−store_cost`; 16×56×₹2,300 = ₹20,60,800 |
| Q7 | City with most negative CM / night order | **Hyderabad (−₹52.14)** | `sql/q07.sql` | City-level ₹5,15,200 fixed pool ÷ city night orders |
| Q8 | Night repeat rate (≥2 / ≥1 night order) | **85.72%** (7,687 / 8,968) | `sql/q08.sql` | Customer-level `COUNT(*) >= 2` over distinct night customers |
| Q9 | Refund rate (% of GMV) since launch | **Night 2.72% \| Day 1.81%** | `sql/q09.sql` | `SUM(refund_gmv) / SUM(gmv)` joined via `parent_order_id` |
| Q10 | Duplicate order rows removed | **3,702** | `sql/q10.sql` | `COUNT(*) - COUNT(DISTINCT order_id)` on `orders_raw` |
| Q11 | Raw rows stamped in UTC | **102,224** | `sql/q11.sql` | `created_at LIKE '%Z'` (0 mismatch vs `source_system='legacy_pos'`) |
| Q12 | Night orders / assigned user & lift | **Free 0.7467 vs Control 0.6501 (+14.85% lift)** | `sql/q12.sql` | ITT denominator from `experiment_assignment` (21,098 vs 20,902) |

---

## 4. Unit Economics (M2)

All five SQL breakdowns (`sql/ue_01` … `ue_07`) reconcile exactly to the Q6 night total (**−₹6,31,513.43**).

### Margin Waterfall — Night vs Day & Hour Bands (₹ per order)

| Segment | Orders | GMV | Disc. | Goods GP (22%) | Fee | Net Rev | Rider | Pack | **Var CM** | Fixed Store | **CM / Order** | Total CM (₹) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Night (00–04)** | 29,343 | 475.08 | −10.84 | 102.13 | +11.58 | 113.71 | −58.00 | −7.00 | **+48.71** | −70.23 | **−21.52** | **−6,31,513.43** |
| **Day (06–23)** | 144,383 | 575.30 | −11.73 | 123.99 | +15.00 | 138.99 | −34.81 | −7.00 | **+97.17** | 0.00 | **+97.17** | **+1,40,30,313.76** |
| Morning (06–11) | 30,545 | 573.51 | −11.63 | 123.61 | +15.00 | 138.61 | −34.00 | −7.00 | +97.61 | 0.00 | +97.61 | +29,81,613.32 |
| Afternoon (12–17) | 49,634 | 577.25 | −11.72 | 124.42 | +15.00 | 139.42 | −34.00 | −7.00 | +98.42 | 0.00 | +98.42 | +48,84,796.40 |
| Evening (18–21) | 49,548 | 574.40 | −11.78 | 123.77 | +15.00 | 138.77 | −34.00 | −7.00 | +97.77 | 0.00 | +97.77 | +48,44,531.53 |
| Late (22–23) | 14,656 | 575.48 | −11.74 | 124.02 | +15.00 | 139.02 | −42.00 | −7.00 | +90.02 | 0.00 | +90.02 | +13,19,372.51 |

### City Breakdown & Break-Even (₹2,300 Fixed Store Cost / Night)

| City | Night Orders | Var CM / Order | Fixed / Order | **CM / Order** | 8-Wk Total CM | Actual Mean Orders/SN | Break-Even / SN | Profitable Store-Nights |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Bengaluru | 10,070 | +₹49.39 | −₹51.16 | **−₹1.77** | −₹17,816 | 45.0 | 46.6 | 98 / 224 (43.8%) |
| Mumbai | 8,973 | +₹48.01 | −₹57.42 | **−₹9.41** | −₹84,422 | 40.1 | 47.9 | 42 / 224 (18.8%) |
| Gurugram | 5,239 | +₹47.68 | −₹98.34 | **−₹50.65** | −₹2,65,380 | 23.4 | 48.2 | 0 / 224 (0.0%) |
| Hyderabad | 5,061 | +₹49.65 | −₹101.80 | **−₹52.14** | −₹2,63,896 | 22.6 | 46.3 | 1 / 224 (0.4%) |
| **All Cities** | **29,343** | **+₹48.71** | **−₹70.23** | **−₹21.52** | **−₹6,31,513** | **32.8** | **47.2** | **141 / 896 (15.7%)** |

**What the data directly finds `[PROVEN BY DATA]`:**
- Before fixed store cost, night is **positive everywhere** (+₹48.71/order overall; every city ₹47.68–₹49.65; every store ₹45.76–₹50.70; even `free_delivery` orders earn +₹37.26).
- **Night earns money on every order; it loses money because the fixed store cost is spread over too few orders.** Bengaluru (45.0 orders/store-night) is close to enough volume (46.6 needed); Gurugram (23.4) and Hyderabad (22.6) would need roughly double (**+105%**). Demand is **not** irrelevant: overall night volume fell **10.3%** from Week 1 (3,946 orders, CM −₹18.96/order) to Week 8 (3,538 orders, CM −₹22.73/order), so losses are widening slightly, not shrinking.
- After fixed store cost, only **1 of 16 stores** is margin-positive (`SBEN01`, Bengaluru: +₹0.25/order, +₹636.62 total), and **141 of 896 store-nights (15.7%)** clear ₹2,300 on actual variable margin.
- **Fair on-time comparison (common yardstick):** Night looks better on headline SLA % (80.31% vs 66.58% day) *only* because it promises **15 minutes** vs **10 minutes** day. On every common yardstick, **night is actually slower**:

| Day Part | Promise | Mean (m) | Median (m) | P90 (m) | Promised SLA % | ≤10 min % | ≤15 min % |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Night** | 15 min | **12.51** | **13.0** | **17.0** | 80.31% | **28.35%** | **80.31%** |
| **Day** | 10 min | **9.12** | **9.0** | **14.0** | 66.58% | **66.58%** | **96.79%** |

- *Decomposition visual:* `outputs/charts/night_margin_decomposition.png` (and interactive Plotly chart in the dashboard Overview tab).
- **Sensitivity checks:**
  - *Store-cost allocation:* Network and city totals stay **−₹6,31,513.43** under per-city, per-store-night, and per-city-hour allocation (all 896 store-nights had ≥1 order); only worst-order fixed cost shifts (₹101.80 → ₹230.00 → ₹247.69).
  - *Including refunds (22% lost gross profit; rider, packaging, fee sunk):* Night CM falls **−₹2.84/order** to **−₹24.36/order (−₹7,14,893)**. Under a harsh 100% GMV absorption stress test, it drops to **−₹34.44/order (−₹10,10,512)**.
  - *Night rider cost ₹58 → ₹34 (day rate):* Turns night positive at **+₹2.48/order (+₹72,719 total)**.
  - *Actual cohorts (50/50 fixed split):* `control` (₹25 fee, 13,589 orders) = +₹61.99 var CM, −₹13.84 CM; `free_delivery` (₹0 fee, 15,754 orders) = +₹37.26 var CM, −₹28.15 CM.

**Proposed levers that require live testing `[UNTESTED SCENARIOS]`:**
- *Scenario A — Trim 02:00–04:00 hours:* Under a pro-rata ₹575/store-hour allocation, Hours 2–3 carry −₹6,25,004 of paper losses while Hour 0 (00:00–01:00) sits at +₹6.90/order (+₹84,758). Actual savings depend on whether fixed store costs genuinely scale down by hour.
- *Scenario B — Consolidate Gurugram & Hyderabad from 4 → 2 night hubs:* If **all** current orders transferred cleanly to the remaining hubs, density would rise from ~23 → ~46 orders/store-night (near break-even). Actual upside depends on how much demand is lost to longer delivery radii.
- *Scenario C — Restore ₹25 fee in Bengaluru & Mumbai:* Holding current volume constant, CM moves to +₹11.49/order (Bengaluru) and +₹4.26/order (Mumbai). Actual outcome depends on fee elasticity and retention once free delivery ends.

---

## 5. Experiment Readout (M4)

**Design & balance:** User-level intent-to-treat (ITT) analysis across all **42,000** assigned users (`21,098` `free_delivery` vs `20,902` `control`, assigned `2026-09-28`). Sample ratio check passes (50.23% vs 49.77%, χ² p = 0.34). City mix (p = 0.49), pre-launch orders and day orders (3.408 vs 3.414, p = 0.83, SMD = −0.002), pre-launch GMV (p = 0.53), and pre-launch AOV (p = 0.14) are all balanced. One minor flag: **tenure** differs by −2.95 days (253.6 vs 256.6, p = 0.0088), though standardised difference is negligible (`|SMD| = 0.026 << 0.10`).

### Outcomes — Free Delivery vs Control (ITT)

| Outcome | Free | Control | Diff (Lift) | 95% CI | Raw p | Holm p (6) |
| :--- | ---: | ---: | :--- | :--- | ---: | ---: |
| a) Night conversion (`≥1` order) | 21.53% | 21.18% | +0.35 pp (+1.67%) | [−0.43, +1.14] pp | 0.3773 | 0.8255 |
| b1) Night orders / assigned user | 0.7467 | 0.6501 | +0.0966 (+14.85%) | [+0.0670, +0.1262] *(Boot: [0.0679, 0.1252])* | <0.0001 | <0.0001 |
| b2) Night orders / converting user* | 3.4685 | 3.0703 | +0.3982 (+12.97%) | [+0.3291, +0.4674] | <0.0001 | — |
| c) Night AOV (clustered by user) | ₹475.54 | ₹474.54 | +₹0.99 (+0.21%) | [−₹4.21, +₹6.19] | 0.7081 | 0.8255 |
| **d1) Night variable CM / user** | ₹27.82 | ₹40.30 | **−₹12.48 (−30.96%)** | [−₹14.16, −₹10.80] *(Boot: [−14.15, −10.79])* | <0.0001 | <0.0001 |
| d2) Night var CM after refunds | ₹25.71 | ₹38.44 | −₹12.73 (−33.13%) | [−₹14.35, −₹11.12] | <0.0001 | — |
| e1) Day orders / assigned user | 3.4539 | 3.4213 | +0.0326 (+0.95%) | [−0.0260, +0.0912] | 0.2752 | 0.8255 |
| e3) Total (day+night) var CM / user | ₹364.37 | ₹371.84 | −₹7.47 (−2.01%) | [−₹13.77, −₹1.16] | 0.0204 | **0.0814** |

*\*b2 conditions on converting (post-treatment selection) and is descriptive only. On total (day+night) variable CM (`e3`), noisy daytime variance (+₹5.01, p = 0.106) leaves the Holm-adjusted p-value borderline (0.0814) — **suggestive, not proven**. Night variable CM (`d1`) is unambiguously negative (p < 1e-45).*

**How sure are we? (Plain-language verdict & MDE):**
| Outcome | Effect (Free − Ctrl) | 95% CI | Raw p | Holm p | Plain Verdict |
| :--- | ---: | :--- | ---: | ---: | :--- |
| Night conversion (`≥1` order) | +0.35 pp | [−0.43, +1.14] pp | 0.377 | 0.826 | **NOISE (underpowered)** — MDE 1.12 pp (5.28% rel) |
| Night orders / assigned user | +0.0966 | [+0.0670, +0.1262] | <0.0001 | <0.0001 | **CLEAR cumulative** *(fades to 0% in W8)* |
| Night AOV (clustered) | +₹0.99 | [−₹4.21, +₹6.19] | 0.708 | 0.826 | **NOISE (flat)** |
| Night variable CM / user | −₹12.48 | [−₹14.16, −₹10.80] | <0.0001 | <0.0001 | **CLEAR (negative)** |
| Day orders / user | +0.0326 | [−0.0260, +0.0912] | 0.275 | 0.826 | **NOISE (no detectable spillover)** — MDE 0.0826 (2.41%) |
| Total (day+night) var CM | −₹7.47 | [−₹13.77, −₹1.16] | 0.020 | **0.081** | **UNCLEAR / SUGGESTIVE** |

**Novelty fade (Weeks 1–8) `[PROVEN BY DATA]`:** Weekly lift in night orders/user fell monotonically: **W1 +36.6%** (p = 5.6e-17) → W2 +27.2% → W3 +12.1% → W4 +14.4% → W5 +10.2% → W6 +12.5% → W7 +7.5% (p = 0.062) → **W8 −0.03% (p = 0.994)**. Linear decay slope = **−4.26 pp/week** (p = 0.0022, R² = 0.825); paired user-level DiD (W8 − W1) = −0.0291 orders/user (p = 1.69e-12). Weekly conversion reversed by Week 8 (6.92% free vs 7.17% control).

**Power & break-even:** At 80% power (α = 0.05), the conversion MDE is **1.12 pp (5.28% rel)** — so the observed +0.35 pp gap is **not distinguishable from noise**. Orders/user (MDE 0.0399) and night var CM/user (MDE ₹2.70) are well powered. To break even on night variable margin, free delivery needed **1.0816 orders/user (+66.37% lift)** vs +14.85% observed.

**Validity & threat checks:**
- **Assignment & fee integrity:** 0 unassigned orders, 0 mismatched groups, 0 `free_delivery` orders charged a fee, 0 `control` orders given ₹0 fee.
- **Promo leakage:** None. `NIGHT15` usage is identical across groups (18.01% free vs 18.25% control, p = 0.592) and does not waive the fee. `SAVE15` by day is identical (17.91% vs 17.87%, p = 0.832).
- **City heterogeneity:** Night variable CM is strongly negative in all 4 cities (Bengaluru −₹12.85, Mumbai −₹12.26, Gurugram −₹10.43, Hyderabad −₹14.23; all p ≤ 2.4e-7).
- **Interference (SUTVA):** Observed ops metrics match (`avg_deliv_min` 12.51 vs 12.52; `on_time%` 80.36% vs 80.26%; refund rate 2.70% vs 2.73%; cancel rate 4.24% vs 3.93%, p = 0.178), though shared dark stores and riders remain a structural caveat.

---

## 6. Interactive Dashboard

I built a self-contained Streamlit dashboard (`dashboard/app.py`, backed by a compact **10.44 MB** parquet fact table `dashboard/data/orders_fact.parquet` containing all 316,981 delivered orders) ready to deploy publicly to Streamlit Community Cloud without login.

- **Live link:** https://zippto-night-owl-vercelsite.vercel.app/ *(zero-lag static Vercel build backed by 304 KB pre-aggregated `cube.json`; Streamlit source also in `dashboard/app.py`)*
- **KPIs:** Delivered orders (with night share %), Gross GMV, Net GMV, AOV, Margin/Order (plus Var CM), Repeat Rate (2+/1+ in current filter), On-Time % *(with prominent 15-min vs 10-min SLA caveat)*, Refund Rate, Total CM.
- **Filters:** Since launch / All 16 weeks toggle *(default = Since launch)*, City, Hour Band, Week, Experiment Group.
- **Tabs:** (1) Overview, Waterfall, Night Margin Split, Fair SLA Toggle & Weekly Trends, (2) Drill-Down (City → Store → Hour), (3) Experiment Readout (Uncertainty Box, weekly lift CIs, novelty fade, outcomes table), (4) **Automated Reconciliation** (17 Q1–Q12 checks + 24 multi-filter SQL checks across Default, Night-only, and Bengaluru-only), (5) **Ask the Data** (safe, read-only SQLite chat/template engine powered by `orders_fact.parquet`, zero external APIs, with 8 verified example questions).
- **Reconciliation result:** **49 / 49 PASS** — 17/17 Q1–Q12 (`+0.0000` numeric diff incl. Q6c `−₹631,513.43`), 24/24 multi-filter SQL checks, and 8/8 Ask-the-Data example checks.

---

## 7. CFO Memo (One-Page Brief)

*(Full standalone PDF saved at `outputs/cfo_memo.pdf`, 1 page A4; source traceability in `outputs/cfo_memo_sources.md`.)*

**Decision:** End broad free night delivery and restore the ₹25 fee via a staged step-back (with a 10% holdout). Do **not** shut down night delivery network-wide: keep Bengaluru and Mumbai open while testing profitability levers, and pause expansion in Gurugram and Hyderabad (84% of losses) while piloting leaner hub/hour scenarios.

**Evidence:** (1) Night earns +₹48.71/order before fixed cost, but loses −₹21.52/order (−₹6,31,513 total) after ₹2,300/store-night fixed cost (actual 32.8 vs ~47.2 break-even orders/store-night). (2) Free delivery lifts orders +14.85% but loses −₹12.48/user in variable margin (95% CI: −₹14.16 to −₹10.80), needing +66% lift to break even. (3) Lift faded from +36.6% (W1) to −0.03% (W8, p = 0.99), with flat conversion (21.53% vs 21.18%, p = 0.38).

**Risks & Next Steps:** 8-week horizon & untested fee-removal churn; total day+night margin Holm p = 0.08 (suggestive, not proven); unfair 15-min vs 10-min SLA comparison; untested cost-scaling/demand-transfer assumptions; shared capacity across arms. Next steps: 4-week staged fee restore (Growth + Pricing), 4-week Gurugram/Hyderabad hub or hours pilot (City Ops + Finance), 6-week rider batching & MOV review (Ops + Product).

---

## 8. AI Judgment & Self-Audit (M7)

Using AI aggressively sped up this build — *and* taught me exactly why every number and conclusion needs independent human verification.

**Where AI helped:**
- Generating boilerplate for `src/clean.py`, the 12 SQLite verification files (`sql/q01.sql`–`q12.sql`), unit-economics waterfalls, bootstrap/cluster-robust experiment tests, the Streamlit dashboard, and structured drafts of this report and memo.

**How I checked AI's work:**
1. **Two independent implementations:** Re-verified all 12 answers in SQLite directly from core tables (`orders_raw`, `refunds_clean`, `stores`, `cost_rider_by_hour`, `experiment_assignment`) against my Python first-pass results — 12/12 exact matches.
2. **Automated 17-check reconciliation:** Built a live test tab inside `dashboard/app.py` asserting exact parity with Q1–Q12 SQL outputs.
3. **Hand calculations:** Spot-checked key unit-economics and experiment metrics by hand — for example, verifying `free_delivery` night variable CM per user: `(0.22 × (475.54 − 10.73) + 0 − 58 − 7) × 0.7467 = 37.26 × 0.7467 = ₹27.82/user` vs `control`: `(0.22 × (474.54 − 10.97) + 25 − 58 − 7) × 0.6501 = 61.99 × 0.6501 = ₹40.30/user` → **−₹12.48/user**.
4. **Assumption audits:** Read every narrative claim critically to separate *proven facts in the data* from *scenario projections dependent on untested assumptions*.

**Where AI was wrong or overstated (all 4 instances caught):**
| # | Error / Overstatement | What It Looked Like | How It Was Detected | The Fix | What I Now Do Differently |
| :- | :--- | :--- | :--- | :--- | :--- |
| **1** *(Main)* | **Overstated Step 3 scenarios as findings** | Draft stated *"cutting 02:00–04:00 eliminates 99% of losses"*, *"2 hubs doubles density to break-even"*, and *"restoring ₹25 makes BLR/MUM profitable"* as proven facts. | Reading conclusions critically against the cost sheet and asking what untested assumptions each claim needed (hourly cost scaling, 100% demand transfer, zero fee elasticity). | Reclassified all three as **UNTESTED SCENARIOS** requiring live 4-week pilots; built the 3-column Evidence Ladder (`PROVEN` / `SUGGESTIVE` / `UNTESTED`). | Tag every business claim with its evidence level *before* drafting any memo or slide. |
| **2** | **AI-run city-mapping script crashed on trailing spaces** | A naive dict lookup ran on raw city strings without trimming whitespace, crashing on `'bengaluru '` (11,624 rows) and `'hyderabad '` (9,041 rows). | Script crash / `NaN` check, then printing all distinct raw values with Python `repr()` to expose invisible whitespace. | Applied `.str.strip().str.lower()` before mapping and added `assert unmapped_cities == 0` in `src/clean.py`. | Always inspect raw keys with `repr()` and assert zero unmapped rows. |
| **3** | **₹0.68 rounding drift in dashboard Q6c** | Automated reconciliation flagged `Q6c Night total CM = −₹631,514.11` instead of SQL's `−₹631,513.43` (−₹0.68). | Live 17-check automated reconciliation test caught the tiny sum drift immediately. | Recomputed `net_revenue` and `contribution_margin` in full `float64` inside `src/build_dashboard_fact.py`. | Never round intermediate row-level columns before aggregating; always run exact sum checks between SQL and BI. |
| **4** | **Misleading night vs day on-time % framing** | Q5 headline showed night `80.31%` vs day `66.58%`, making night look faster without context. | Checking `promised_minutes` alongside `delivered_minutes` and computing common-yardstick cutoffs (≤10m / ≤15m). | Built common-yardstick SLA table (≤10m: 28.4% night vs 66.6% day; P90: 17 vs 14 min) and added an SLA caveat banner everywhere. | Always inspect denominators and thresholds behind headline rate comparisons. |

**What AI could NOT do:** AI accelerated coding, SQL cross-checks, and drafting enormously, **but it could not own the business judgement**. It could not decide how much short-term loss Zippto should tolerate to preserve optionality in Bengaluru and Mumbai, weigh the churn risk of abruptly removing free delivery versus phasing it out with a holdout, or tune the memo's framing so uncertainty felt honest rather than evasive. Those trade-offs—and catching when a confident-sounding sentence overreached the evidence—still required human ownership.

---

## 9. Limitations & What I Would Do Next

- **8-week observation window:** Long-run night demand and potential churn from *removing* free delivery are unproven. A staged 4-week step-back with a 10% holdout directly measures removal elasticity.
- **No store-level P&L variance:** The dataset applies a flat ₹2,300/store-night cost across all 16 stores and 4 cities. In reality, rent and overnight staffing likely differ between Gurugram, Hyderabad, Mumbai, and Bengaluru — finance should validate actual store invoices before closing any hub.
- **Shared-capacity interference (SUTVA):** Both experiment arms share the same 16 dark stores and riders. While average delivery times match (12.51 vs 12.52 min), a clean geo-switchback or store-level test would eliminate any residual spillover.
- **Customer LTV beyond 16 weeks:** Margin here captures direct 8-week order economics only. Next, I would track 6-month retention of night cohorts and test targeted free-delivery thresholds (e.g., free above ₹600) rather than unconditional waivers.

---

## 10. Evidence Ladder (Findings vs Suggestive Signals vs Untested Scenarios)

| PROVEN BY DATA | SUGGESTIVE | UNTESTED SCENARIOS |
| :--- | :--- | :--- |
| Night loses −₹21.52/order (−₹6,31,513 total) after fixed store cost vs +₹97.17/order day. | Total (day+night) free-delivery margin loss: −₹7.47/user (raw p = 0.020, **Holm p = 0.081**). | Trimming 02:00–04:00 eliminates ~99% of losses *(assumes store cost scales by hour)*. |
| Night earns +₹48.71/order **before** fixed store cost everywhere (even free orders earn +₹37.26). | Night conversion gap: +0.35 pp (21.53% vs 21.18%, p = 0.38; underpowered vs 1.12 pp MDE). | Consolidating GUR/HYD 4 → 2 hubs reaches break-even *(assumes full demand transfer)*. |
| Fixed store cost spread over too few orders drives losses: BLR 45.0 vs 46.6 needed; GUR 23.4 & HYD 22.6 need ~double (+105%). Night volume fell 10.3% W1→W8. | Hyderabad individual night-order lift: +10.5% (p = 0.056); all 4 cities still lose variable CM (p ≤ 2.4e-7). | Restoring ₹25 fee makes BLR (+₹11.49/ord) & MUM (+₹4.26/ord) profitable *(assumes volume holds)*. |
| Free delivery destroys night variable margin: −₹12.48/user (95% CI: −₹14.16 to −₹10.80, p < 0.0001), needing +66% lift vs +14.85% observed. | Day-order spillover (causal ITT): +0.0326 orders/user (p = 0.275; MDE 2.41%). | Removing free delivery causes low churn *(requires staged step-back + holdout)*. |
| Promotional lift faded to zero: +36.6% (W1) → −0.03% (W8, p = 0.994); −4.26 pp/week (p = 0.0022). | Observational DiD on day orders (night vs non-night users): −0.053 (p = 0.089, not causal). | 4-week demand forecast W9–W12 (~−₹85k/wk at current fees) *(assumes no shocks)*. |
| Night is slower than day on common yardsticks: ≤10m 28.4% vs 66.6%; ≤15m 80.3% vs 96.8%; mean 12.51 vs 9.12 min; P90 17 vs 14 min. | Long-run habit beyond 8 weeks (extrapolation only). | Rider batching / MOV lifts var CM to ≥₹55 *(operational feasibility untested)*. |

---

## 11. Bonus Analyses (+30)

### 11.1 Day-Order Spillover — Do Night Users Order More by Day?
| Analysis | Group 1 Mean | Group 2 Mean | Diff | 95% CI | p-value | Interpretation |
| :--- | ---: | ---: | ---: | :--- | ---: | :--- |
| **a) Causal ITT:** Free vs Control (post day orders/user) | 3.4539 | 3.4213 | **+0.0326** | [−0.0260, +0.0912] | 0.2752 | **Trust this `[SUGGESTIVE/NOISE]`.** MDE = 0.0826 (2.41% rel); rules out large spillover/cannibalisation, not tiny shifts. |
| b1) Obs. PRE-launch day orders (night vs others) | 3.4539 | 3.3991 | +0.0548 | [−0.0162, +0.1258] | 0.1300 | Selection-bias baseline gap (tenure diff +1.6d, p = 0.243). |
| b2) Obs. POST-launch day orders (night vs others) | 3.4391 | 3.4373 | +0.0018 | [−0.0694, +0.0731] | 0.9600 | Confounded by pre-launch gap. |
| b3) Obs. DiD (post − pre, night vs others) | −0.0148 | +0.0382 | −0.0530 | [−0.1141, +0.0081] *(Boot: [−0.1130, +0.0112])* | 0.0889 | Observational only — **not significant** at α = 0.05. |
| d) Within-user paired (night users only, n = 8,968) | 3.4391 | 3.4539 | −0.0148 | — | 0.5914 | Zero detectable cannibalisation of day orders. |

*Verdict:* Neither the randomised experiment **(a)** nor the observational DiD **(b)** shows statistically significant daytime halo or cannibalisation. Always rely on **(a)** for causality because **(b)** compares self-selected night adopters to non-adopters.

### 11.2 4-Week Night Demand Forecast by City (Launch Weeks 9–12) `[UNTESTED]`
**Method & Backtest (fit W1–W6, predict W7–W8):** Damped linear trend (φ = 0.5) beat both naive "last week" and undamped linear trend across the 4 cities:
- **Average MAPE (W7–W8):** **Damped trend 2.52%** vs Naive **3.06%** vs Linear **3.95%** (city damped MAPEs: Bengaluru 2.39%, Mumbai 1.40%, Gurugram 3.34%, Hyderabad 2.94%).
- **Why damped:** Undamped linear trend overshoots the initial Week 1–2 novelty drop; φ = 0.5 captures the fading trend (−10.3% W1→W8) without forcing demand to zero.

| Week | Low Orders | **Base Orders** | High Orders | Expected CM (Curr Fee, ₹) | Expected CM (₹25 Fee Scenario*, ₹) |
| :-: | ---: | ---: | ---: | ---: | ---: |
| W9 | 3,332 | **3,513** | 3,732 | **−₹84,475** | −₹38,785 |
| W10 | 3,293 | **3,498** | 3,730 | **−₹85,113** | −₹39,589 |
| W11 | 3,259 | **3,493** | 3,730 | **−₹85,432** | −₹39,992 |
| W12 | 3,226 | **3,489** | 3,730 | **−₹85,592** | −₹40,193 |

*\*UNTESTED SCENARIO: assumes volume holds when restoring ₹25 fee. By city (W9 base): Bengaluru turns +₹10,227/wk and Mumbai +₹4,983/wk; Gurugram (−₹26,610/wk) and Hyderabad (−₹27,385/wk) remain deeply negative. Total 4-week expected loss at current fees: **−₹3,40,612** (~₹44.3 lakh/year run rate). Forecast chart: `outputs/charts/night_demand_forecast.png`.*

### 11.3 "Ask the Data" Tab (Safe Read-Only SQL in Dashboard)
Built a zero-API, self-contained **Ask the Data** tab (`dashboard/ask_engine.py`) backed by an in-memory **read-only SQLite** copy of `dashboard/data/orders_fact.parquet` (no raw CSV or git-ignored `.db` needed). Every query is validated as a single `SELECT`/`WITH` with forbidden-keyword blocking, `LIMIT 100` enforcement, and a SQLite engine-level read-only authorizer. **8 / 8 canonical example questions (Q3, Q4, Q5, Q6, Q7, Q8, Q9, Q12) PASS** exact automated checks, and unrecognized or malicious inputs are politely refused without inventing answers.
