# Zippto "Night Owl" — Live Walkthrough Prep Guide

Short, plain-English, rehearsable answers with exact numbers ready for the panel.

---

## Part A: Three Core Walkthrough Explanations

### 1. One Cleaning Decision (Refund Timestamps, Deduplication & UTC→IST)
**Best decision to highlight: Joining refunds by `parent_order_id` — plus fixing UTC timestamps first.**
- Every legacy POS row (`102,224` raw rows, 30% of the dataset) arrived stamped in **UTC** ending in `'Z'`. If you didn't add **+5h30m**, a huge chunk of late-evening orders (18:30–22:29 UTC) would shift across midnight into the wrong day/night bucket and wreck Q3–Q9.
- Similarly, after deduplicating **3,702** duplicate `order_id` pairs (all pairs of 2, identical after UTC→IST and city normalisation — including 1,794 pairs that differed in raw city spelling!), we found **10,005** refund rows logged **exactly 6.0 hours after** their parent order.
- Because of that 6-hour lag, **4,303 refunds** flip between night and day (e.g., a 01:00 IST night order refunded at 07:00 IST looks like a day refund), and **33 pre-launch orders** carry post-launch refund timestamps. Joining refunds by `parent_order_id` guarantees every refund sits with the exact order, city, and hour band that actually caused it — keeping Q2 (net GMV) and Q9 (2.72% night vs 1.81% day refund rate) completely clean.

### 2. How Contribution Margin Is Computed (Step by Step, Night Numbers)
Start from one average delivered night order (29,343 night orders, since 28 Sep 2026):
1. **Gross GMV:** `₹475.08`
2. **Minus discounts:** `−₹10.84` → net goods value = `₹464.24`
3. **Zippto goods gross profit (22%):** `0.22 × ₹464.24 = ₹102.13`
4. **Plus delivery fee collected:** `+₹11.58` *(₹0 on 15,754 free orders, ₹25 on 13,589 control orders)*
5. **= Net revenue:** **`₹113.71`**
6. **Minus night rider cost (00:00–03:59 IST rate):** `−₹58.00`
7. **Minus packaging cost:** `−₹7.00`
8. **= Variable contribution margin (before store cost):** **`+₹48.71`** *(positive everywhere!)*
9. **Minus fixed night store cost:** `16 stores × 56 nights × ₹2,300 = ₹20,60,800 ÷ 29,343 orders = −₹70.23` *(city-level: ₹5,15,200 ÷ each city's night orders)*
10. **= Final contribution margin per night order:** **`−₹21.52`** (`−₹6,31,513.43` total over 8 weeks).

*(Compare day: ₹575.30 GMV → ₹138.99 net rev − ₹34.81 avg rider − ₹7 packaging − ₹0 night store cost = **+₹97.17/order**.)*

### 3. Could the Experiment Result Be Wrong?
**Short answer: Probably not for the main negative verdict on free delivery — though a few honest caveats apply.**
- **What I checked (and passed):**
  - Randomisation / SRM: `21,098` vs `20,902` (`p = 0.34`), balanced city mix (`p = 0.49`), balanced pre-launch orders (`p = 0.83`), GMV (`p = 0.53`), AOV (`p = 0.14`). *(Small −2.95 day tenure diff, `p = 0.0088`, tiny SMD `−0.026`.)*
  - Assignment & fee integrity: 0 unassigned orders, 0 wrong group fees, 0 `free_delivery` orders charged a fee.
  - Promo leakage: `NIGHT15` used identically in both arms (`18.01%` vs `18.25%`, `p = 0.59`).
  - Multiple testing: Applied Holm-Bonferroni across 6 primary outcomes. Night var CM stays overwhelmingly negative (`p < 1e-45`); total day+night var CM becomes borderline (`p_holm = 0.081`).
  - Observed interference proxies: Delivery time (`12.51` vs `12.52 min`), on-time % (`80.36%` vs `80.26%`), refund rate (`2.70%` vs `2.73%`), cancel rate (`4.24%` vs `3.93%`, `p = 0.18`) are all equal.
- **What I could NOT rule out:**
  - Shared-store / shared-rider spillover (SUTVA) — a store-level or geo-switchback test would fix this.
  - 8-week horizon — long-run habit beyond 8 weeks and churn from *removing* free delivery are untested.
  - Why I still trust the core verdict: free delivery lost **−₹12.48/user** (`p < 1e-45`), needed **+66% lift** to break even, and Week 8 lift hit **−0.03%** — even modest noise couldn't flip that conclusion.

---

## Part B: Ten Likely Follow-Up Questions & Crisp Answers

1. **Why keep Bengaluru open if it's still −₹1.77/order?**  
   Because it's practically at break-even (45.0 vs 46.6 orders/store-night needed; just −₹17.8k lost over 8 weeks), and `SBEN01` is already profitable (+₹0.25/order). Half its orders currently pay ₹0 delivery fee — restoring the ₹25 fee (if retention holds in a staged test) adds ~₹13/order in average revenue.

2. **Why not use conversion as the primary metric?**  
   Two reasons: (1) free delivery mostly moves **repeat frequency** among existing night shoppers (`85.7%` repeat rate), not first-time trial; and (2) conversion (`21.53%` vs `21.18%`, `+0.35 pp`) is underpowered against our 1.12 pp MDE (`p = 0.38`), whereas **variable CM per assigned user** directly answers the CFO's P&L question.

3. **Why is the on-time % comparison unfair (80.31% night vs 66.58% day)?**  
   Night orders promise **15 minutes** (avg delivered `12.51 min`), while day orders promise **10 minutes** (avg delivered `9.12 min`). Night looks "better" solely because the SLA bar is 50% looser, not because riders are faster.

4. **Why is fixed store cost spread by city instead of per store-night?**  
   Two reasons: first, it matches the case study's exact Q6 definition (`₹2,300 × city night stores × 56 nights ÷ city night orders`, including 0-order nights in principle); second, **every single one of the 896 store-nights had ≥1 order**, so total network CM (`−₹6,31,513.43`) and city totals are **identical** across per-city, per-store-night, and per-city-hour allocation.

5. **Wait — why did you say Week 8 lift faded to 0% if the headline Q12 lift is +14.85%?**  
   Q12 pools all 8 weeks together. Because **Week 1 (+36.6%) and Week 2 (+27.2%)** had huge novelty spikes, the 8-week average stays +14.85% even though the lift fell steadily (`−4.26 pp/week`, `p = 0.0022`) to **−0.03% in Week 8 (`p = 0.994`)**. Looking only at a pooled average hides the trend!

6. **Did free delivery cannibalise day orders?**  
   No statistically significant cannibalisation — or halo. Day orders/user were `3.4539` (free) vs `3.4213` (control), diff `+0.0326` (`+0.95%`, `p = 0.275`, MDE = `2.41%`).

7. **Why wasn't total (day + night) margin loss "proven"?**  
   Raw `p` is `0.0204` (`−₹7.47/user`), because daytime variable CM happened to be noisy and slightly higher in the free arm (`+₹5.01/user`, `p = 0.106`). After Holm-Bonferroni adjustment across our 6 primary outcomes, `p_holm = 0.0814` — suggestive, not conclusive at α = 0.05. Meanwhile, **night** variable CM loss (`−₹12.48/user`) is `p < 1e-45`.

8. **Are Gurugram & Hyderabad hopeless, or could they work?**  
   Their **unit margin before store cost is identical to Bengaluru** (`+₹47.68` and `+₹49.65` vs `+₹49.39`!). They only lose −₹51/−₹52 per order because each store averages ~23 orders/night instead of ~45. That's why I recommend piloting 2 consolidated hubs or shorter hours *before* permanently exiting — testing whether demand transfers and fixed costs drop.

9. **What happened to refunds in Q6 vs Q9?**  
   Baseline Q6 matches the prompt formula (`excl. refunds`) at `−₹21.52/order`. In Step 3 sensitivity, deducting `22% × refunded GMV` as lost gross profit lowers night CM by `−₹2.84/order` to `−₹24.36/order` (`−₹7,14,893`). Even under a harsh 100% GMV absorption test, it's `−₹34.44/order`. So refunds deepen the loss slightly without changing the decision.

10. **What was the single biggest thing AI got wrong, and how did you catch it?**  
    My main example is **overclaiming scenarios as findings in Step 3**: the AI first wrote that cutting 02:00–04:00 eliminates 99% of losses, consolidating hubs doubles density to break-even, and restoring ₹25 makes Bengaluru/Mumbai profitable — all ignoring untested assumptions (cost scaling by hour, full demand transfer, zero fee elasticity). I reclassified all three as live pilot scenarios. Concrete code catches alongside that: an AI-run city-mapping script crashed on trailing spaces (`'bengaluru '`, `'hyderabad '`) before we added `strip().lower()` + `assert unmapped_cities == 0`, and my 17-check reconciliation caught a ₹0.68 rounding drift on Q6c (`−631,514.11` vs `−631,513.43`).
