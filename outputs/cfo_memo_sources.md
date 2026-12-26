# CFO Memo — Exact Number Traceability Ledger

Every figure cited in `outputs/cfo_memo.md` and `outputs/cfo_memo.pdf` maps directly to a verified output file below:

| Number in CFO Memo | Exact Value | Source File |
| :--- | :--- | :--- |
| Delivered night orders (since launch) | 29,343 | `outputs/answer_table.csv` (Q3), `outputs/unit_economics/waterfall_night_vs_day.csv` |
| Total delivered orders since launch (footer) | 173,726 | `outputs/answer_table.csv` (Q3), `sql/q03.sql` |
| Night variable CM / order (before fixed store cost) | +₹48.7096 (+₹48.71) | `outputs/unit_economics/waterfall_night_vs_day.csv` |
| Fixed night store cost per store-night & total | ₹2,300 × 16 × 56 = ₹20,60,800 (₹20.61 lakh) | `data_extracted/cost_sheet.json`, `sql/q06.sql` |
| Night CM / order (after fixed store cost) | −₹21.5218 (−₹21.52) | `outputs/answer_table.csv` (Q6), `outputs/unit_economics/waterfall_night_vs_day.csv` |
| Day CM / order | +₹97.1743 (+₹97.17) | `outputs/answer_table.csv` (Q6), `outputs/unit_economics/waterfall_night_vs_day.csv` |
| Total 8-week night CM | −₹6,31,513.43 (−₹6,31,513) | `outputs/unit_economics/waterfall_night_vs_day.csv`, `sql/ue_01_night_vs_day.sql` |
| City share of loss (Gurugram + Hyderabad) | (−265,380 − 263,896) / −631,513 = 83.8% (≈84%) | `outputs/unit_economics/waterfall_city_daypart.csv` |
| Break-even orders / store-night (All + 4 cities) | All 47.22 · BLR 46.57 · MUM 47.91 · GUR 48.23 · HYD 46.32 | `outputs/unit_economics/breakeven_analysis.csv` |
| Actual mean orders / store-night (All + 4 cities) | All 32.75 · BLR 44.96 · MUM 40.06 · GUR 23.39 · HYD 22.59 | `outputs/unit_economics/breakeven_analysis.csv` |
| City-level Var CM / CM / 8-week loss table | BLR −1.77 (−17,816) · MUM −9.41 (−84,422) · GUR −50.65 (−265,380) · HYD −52.14 (−263,896) | `outputs/unit_economics/waterfall_city_daypart.csv` |
| Experiment sample size | 42,000 (21,098 free vs 20,902 control) | `outputs/experiment/randomisation_check.csv`, `sql/q12.sql` |
| Cumulative night orders/user lift | +14.85% (0.7467 vs 0.6501) | `outputs/answer_table.csv` (Q12), `outputs/experiment/outcomes_summary.csv` |
| Night variable CM / user diff & 95% CI | −₹12.48 [−₹14.16, −₹10.80] | `outputs/experiment/outcomes_summary.csv` |
| Total var CM destroyed in free arm | −₹12.4774 × 21,098 = −₹2,63,248 | `outputs/experiment/outcomes_summary.csv` |
| Variable CM per free vs control order | ₹37.26 vs ₹61.99 | `outputs/unit_economics/sensitivity_fee_cohorts.csv` |
| Break-even lift needed for free delivery | +66.37% (1.0816 orders/user) | `src/experiment_readout.py` console output |
| Weekly lift fade (W1 vs W8) & slope | W1 +36.57% → W8 −0.03% (`p=0.994`); slope −4.26 pp/wk (`p=0.0022`) | `outputs/experiment/weekly_novelty.csv`, `outputs/experiment/novelty_trend_test.csv` |
| Night conversion & p-value | 21.53% vs 21.18% (`p=0.3773`) | `outputs/experiment/outcomes_summary.csv` |
| Total (day+night) var CM diff & Holm p | −₹7.47/user, Holm `p=0.0814` | `outputs/experiment/outcomes_summary.csv` |
| On-time % & SLA promise / actual delivery time | Night 80.31% (15 min / 12.51 min) · Day 66.58% (10 min / 9.12 min) | `outputs/answer_table.csv` (Q5), `sql/q05.sql` |
| Night vs day rider cost & night AOV | ₹58 vs ₹34 day; AOV ₹475.08 | `data_extracted/cost_rider_by_hour.csv`, `outputs/answer_table.csv` (Q4) |
