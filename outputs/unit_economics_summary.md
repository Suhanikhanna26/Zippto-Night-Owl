# Zippto Night Owl — Step 3: Unit Economics Summary (M2, 18 pts)

> **Scope:** Cleaned, delivered orders since launch (`2026-09-28` to `2026-11-22 IST`; 173,726 total orders: 29,343 night, 144,383 day). Refunds joined by `parent_order_id`. All 5 SQL breakdowns reconcile exactly to Q6 night total (**−₹631,513.43**).

## 1. Headline Verdict
**Yes, night orders are profitable BEFORE fixed store cost (+₹48.71/order variable CM everywhere), but NO, they are NOT profitable overall AFTER fixed store cost (−₹21.52/order, −₹631,513.43 over 8 weeks).**

Night loses money for two structural reasons — **low store-night density** (fixed cost is ₹70.23/order vs variable CM ₹48.71/order) and **weaker unit economics** (AOV ₹100 lower, rider cost ₹23.19 higher, and avg delivery fee ₹3.42 lower than day).

## 2. Margin Waterfall — Night vs Day & Hour Bands (per order, ₹)

| Segment | Orders | GMV | Discount | Goods GP (22%) | Deliv. Fee | Net Rev | Rider | Pack | **Var CM** | Fixed Store | **CM / Order** | Total CM (₹) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Night (00–04)** | 29,343 | 475.08 | −10.84 | 102.13 | +11.58 | 113.71 | −58.00 | −7.00 | **+48.71** | −70.23 | **−21.52** | **−6,31,513.43** |
| **Day (all 06–23)** | 144,383 | 575.30 | −11.73 | 123.99 | +15.00 | 138.99 | −34.81 | −7.00 | **+97.17** | 0.00 | **+97.17** | **+1,40,30,313.76** |
| Morning (06–11) | 30,545 | 573.51 | −11.63 | 123.61 | +15.00 | 138.61 | −34.00 | −7.00 | +97.61 | 0.00 | +97.61 | +29,81,613.32 |
| Afternoon (12–17) | 49,634 | 577.25 | −11.72 | 124.42 | +15.00 | 139.42 | −34.00 | −7.00 | +98.42 | 0.00 | +98.42 | +48,84,796.40 |
| Evening (18–21) | 49,548 | 574.40 | −11.78 | 123.77 | +15.00 | 138.77 | −34.00 | −7.00 | +97.77 | 0.00 | +97.77 | +48,44,531.53 |
| Late (22–23) | 14,656 | 575.48 | −11.74 | 124.02 | +15.00 | 139.02 | −42.00 | −7.00 | +90.02 | 0.00 | +90.02 | +13,19,372.51 |

## 3. Is Night Margin-Positive Anywhere?
- **By city:** No (all 4 cities negative), though Bengaluru is near break-even (−₹1.77/order, −₹17.8k total) and Mumbai is close (−₹9.41, −₹84.4k). Gurugram (−₹50.65, −₹265.4k) and Hyderabad (−₹52.14, −₹263.9k) drive **83.8%** of total night losses.
- **By store (16 stores):** **1 store is positive**: `SBEN01` (Bengaluru) at **+₹0.25/order (+₹636.62)** with 46.21 orders/store-night. The other 15 stores are negative.
- **By store-night (896 total):** **141 / 896 (15.7%)** beat ₹2,300 actual variable CM — Bengaluru **98/224 (43.8%)**, Mumbai **42/224 (18.8%)**, Hyderabad **1/224 (0.4%)**, Gurugram **0/224 (0.0%)**.
- **By hour (pro-rata ₹575/store-hr fixed cost):** **Hour 0 (00:00–01:00) is profitable at +₹6.90/order (+₹84,758)** — Bengaluru (+₹19.16) and Mumbai (+₹14.45). Hours 2–3 lose **−₹625,004 (99.0% of total night loss)** despite handling only 28.2% of night orders!

## 4. Break-Even Analysis (₹2,300 fixed store cost / night)

| Scope | Var CM / Order | Break-even Orders / Store-Night | Actual Mean (Median, P10–P90) | Vol Lift Needed | Profitable Store-Nights | Fee Needed at Curr Vol | AOV Needed at Curr Vol |
| :--- | ---: | ---: | :--- | ---: | ---: | ---: | ---: |
| **ALL CITIES** | ₹48.71 | **47.2** | 32.8 (31.0, 19–49) | +44.2% | 141 / 896 (15.7%) | ₹33.10 *(curr ₹11.58)* | ₹572.90 *(curr ₹475.08)* |
| Bengaluru | ₹49.39 | **46.6** | 45.0 (45.0, 35–54) | +3.6% | 98 / 224 (43.8%) | ₹13.51 *(curr ₹11.75)* | ₹485.36 *(curr ₹477.32)* |
| Mumbai | ₹48.01 | **47.9** | 40.1 (40.0, 32–49) | +19.6% | 42 / 224 (18.8%) | ₹20.74 *(curr ₹11.33)* | ₹515.70 *(curr ₹472.94)* |
| Gurugram | ₹47.68 | **48.2** | 23.4 (23.0, 18–29) | +106.2% | 0 / 224 (0.0%) | ₹62.04 *(curr ₹11.38)* | ₹701.64 *(curr ₹471.39)* |
| Hyderabad | ₹49.65 | **46.3** | 22.6 (22.5, 17–30) | +105.0% | 1 / 224 (0.4%) | ₹64.03 *(curr ₹11.89)* | ₹715.23 *(curr ₹478.21)* |

## 5. Sensitivity Analysis
- **Store cost allocation:** Total network and city CM are **invariant** (`−₹631,513.43`) across per-city, per-store-night, and per-city-hour allocation because all 896 store-nights had ≥1 order. Only the max cost per order changes: ₹101.80 (per city) → ₹230.00 (per store-night) → ₹247.69 (per city-hour).
- **Including refunds:**
  - *Assumption (standard):* Zippto loses `22% × refunded GMV` as lost gross profit; rider, packaging, and delivery fee remain sunk. Night CM drops **−₹2.84/order** to **−₹24.36/order (−₹714,893.05 total)**.
  - *Harsh stress test (100% refunded GMV absorbed by Zippto):* Night CM drops to **−₹34.44/order (−₹1,010,511.71 total)**.
- **Night rider cost ₹58 → ₹34 (day rate):** Only lever that turns night profitable *on its own* at current volume: CM improves **+₹24.00/order** to **+₹2.48/order (+₹72,718.57 total)**.
- **Delivery fee (volume held fixed — *upper bound!*):**
  - All orders at ₹25 (`control` fee): −₹8.10/order (−₹237,663) — note **Bengaluru turns +₹11.49/order** and **Mumbai +₹4.26/order**!
  - All orders at ₹0 (`free_delivery` fee): −₹33.10/order (−₹971,238).
  - *Actual cohorts (incl. volume effect, splitting fixed cost 50/50):* `control` = 13,589 orders, Var CM **+₹61.99**, CM **−₹13.84**; `free_delivery` = 15,754 orders, Var CM **+₹37.26**, CM **−₹28.15** (higher volume does NOT offset the lost ₹25 fee!).

## 6. Weekly Trend (Launch Weeks 1–8)
Night volume **declined −10.3%** from Week 1 (`3,946` orders, 35.2/store-night) to Week 8 (`3,538`, 31.6/store-night). Weekly CM/order worsened from **−₹18.96 (W1)** to **−₹22.73 (W8)** (worst: −₹23.82 in W4). Even as avg fee rose from ₹10.51 → ₹12.44 (novelty fade in `free_delivery`), lower order density pushed fixed cost/order from ₹65.28 → ₹72.81.

## 7. What Would Fix Night?
1. **Cut low-demand hours (02:00–04:00 IST):** Eliminates **99%** of night losses immediately (₹515,200/hr fixed cost pool vs falling order demand).
2. **Restrict or consolidate stores in Gurugram & Hyderabad:** Halving from 4 → 2 night hubs per city doubles density from ~23 → ~46 orders/store-night (right at break-even!).
3. **End broad free delivery (restore ₹25 fee):** Turns Bengaluru (+₹11.49/order) and Mumbai (+₹4.26/order) margin-positive if retention holds (tested causally in Step 4).
4. **Raise night rider utilization / lower per-order rider cost below ₹55.52** (e.g., batching 2+ orders in Hour 0–1) or add a small-basket minimum/MOV to lift AOV toward ₹550+.

*CSV outputs:* `outputs/unit_economics/*.csv` | *SQL scripts:* `sql/ue_01_*.sql` … `sql/ue_07_*.sql`.
