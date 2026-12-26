# MEMO — Zippto Night Owl: Decision on Midnight-to-4 AM Delivery

**To:** Chief Financial Officer  
**From:** Data Analytics Team  
**Date:** 25 December 2026  
**Subject:** End free night delivery now; keep night open in Bengaluru & Mumbai, pilot leaner ops in Gurugram & Hyderabad  

---

### Decision
**1. End broad free night delivery and restore the ₹25 fee** via a short, staged step-back with a 10% holdout. `[PROVEN: current fee loses margin]`  
**2. Do NOT shut down night delivery network-wide.** Keep all 4 stores open midnight–4 AM in **Bengaluru** and **Mumbai** while improving economics. In **Gurugram** and **Hyderabad** (84% of night losses), pause expansion and pilot leaner operations—shorter hours or fewer hubs—before committing further fixed cost. `[UNTESTED: savings depend on live pilot]`

### Three Pieces of Evidence

1. **Night earns money on every order, but loses money because fixed store cost is spread over too few orders.** `[PROVEN]`  
   Across 29,343 delivered night orders (8 weeks), night earns **+₹48.71/order** before fixed store cost. After ₹2,300 per store per night (₹20.61 lakh total), night loses **−₹21.52/order** (**−₹6,31,513** total) vs **+₹97.17/order** by day. Bengaluru (45.0 orders/store-night) is close to break-even (46.6); Mumbai (40.1 vs 47.9) is within reach; Gurugram (23.4) and Hyderabad (22.6) would need roughly double (**+105%**). Demand still matters: night volume fell **10.3%** from Week 1 to Week 8, projecting **~−₹85k/week** over the next 4 weeks without action. `[UNTESTED forecast]`

2. **Free delivery does not pay for itself.** `[PROVEN]`  
   In the 42,000-user randomised test, waiving the ₹25 fee lifted cumulative night orders by **+14.85%** per assigned user, but cut night variable margin by **−₹12.48/user** (95% CI: −₹14.16 to −₹10.80; **−₹2,63,248** lost in the free arm). At ₹37.26 earned per free order vs ₹61.99 paid, break-even requires **+66% more orders**—over 4× the observed lift.

3. **The promotional lift is fading to zero, with no conversion or day-order surge.** `[PROVEN: fade]`  
   Weekly order lift fell from **+36.6% (W1)** to **−0.03% (W8, p = 0.99; −4.3 pp/wk, p = 0.002)**. Night conversion barely moved (**21.53%** vs **21.18%**, p = 0.38; underpowered vs 1.12 pp MDE) `[SUGGESTIVE/NOISE]`, and day orders showed no detectable spillover (**+0.033/user**, p = 0.28) `[SUGGESTIVE]`.

| City | Night Orders | Actual / Store-Night | Break-Even / Store-Night | Var CM / Order | CM / Order | 8-Week Night CM |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Bengaluru** | 10,070 | 45.0 | 46.6 | +₹49.39 | **−₹1.77** | −₹17,816 |
| **Mumbai** | 8,973 | 40.1 | 47.9 | +₹48.01 | **−₹9.41** | −₹84,422 |
| **Gurugram** | 5,239 | 23.4 | 48.2 | +₹47.68 | **−₹50.65** | −₹2,65,380 |
| **Hyderabad** | 5,061 | 22.6 | 46.3 | +₹49.65 | **−₹52.14** | −₹2,63,896 |
| **All Cities** | **29,343** | **32.8** | **47.2** | **+₹48.71** | **−₹21.52** | **−₹6,31,513** |

### Risks & What We Do Not Know
- **Removal risk & 8-week horizon:** Only 8 weeks observed; taking free delivery away from existing users is untested—use a staged step-back with a holdout. `[UNTESTED]`
- **Total (day + night) margin certainty:** Combined loss (−₹7.47/user) is **suggestive, not proven** after multiple-testing adjustment (**Holm p = 0.081**). `[SUGGESTIVE]`
- **Night is actually slower than day:** Headline on-time % (80.3% vs 66.6% day) reflects a looser **15-min** vs **10-min** promise. On common yardsticks, night trails day (≤10m: 28.4% vs 66.6%; ≤15m: 80.3% vs 96.8%; P90: 17 vs 14 min). `[PROVEN]`
- **Untested scenarios & shared capacity:** Cutting 02:00–04:00 or consolidating hubs assumes costs scale by hour or demand transfers cleanly. Both experiment groups also share stores and riders. `[UNTESTED]`

### Next Steps
1. **Staged fee restore (Growth + Pricing, W1–W4):** Restore ₹25 fee in steps with a 10% holdout. *Check:* orders/user drop ≤ 5% vs holdout and variable margin/user rises sharply.
2. **Low-density city pilot (City Ops + Finance, W1–W4):** Test trimming 02:00–04:00 or 4 → 2 hubs in Gurugram/Hyderabad, tracking actual invoices and order spill. *Check:* net weekly loss falls with no day-order decline.
3. **Night cost & basket review (Ops + Product, W1–W6):** Test rider batching (₹58 vs ₹34 day) and a higher MOV to nudge AOV from ₹475 toward ₹530+. *Check:* variable CM/order ≥ ₹55 and total night CM ≥ ₹0 in BLR/MUM.
