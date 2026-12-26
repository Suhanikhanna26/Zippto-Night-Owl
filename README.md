# Zippto "Night Owl" Case Study

End-to-end data analysis of Zippto's midnight-to-4 AM grocery delivery launch (4 cities, 16 weeks, 340,249 raw order rows, 42,000-user free-delivery experiment).

## Key Links
- **Live Dashboard (Vercel — instant, public, no login):** https://zippto-night-owl-vercelsite.vercel.app/
- **GitHub Repository (Public):** https://github.com/Suhanikhanna26/Zippto-Night-Owl
- **Full Report (PDF, public link):** https://github.com/Suhanikhanna26/Zippto-Night-Owl/blob/main/outputs/report.pdf *(Word doc: [`outputs/report.docx`](outputs/report.docx))*
- **One-Page CFO Memo (PDF):** https://github.com/Suhanikhanna26/Zippto-Night-Owl/blob/main/outputs/cfo_memo.pdf
- **SQL Queries (22 verified SQLite scripts):** https://github.com/Suhanikhanna26/Zippto-Night-Owl/tree/main/sql
- **Dataset (v1.1 zip — not committed here):** Download externally into `data_extracted/` to reproduce from raw CSVs

## Dashboard Preview (Christmas Year-End Review Theme)
![Zippto Night Owl Hero & KPIs](outputs/screenshots/christmas_top.png)
![Margin Split & Fair On-Time Comparison](outputs/screenshots/christmas_decomp_sla.png)

## Headline Finding
- **Night earns money on every order (+₹48.71 before fixed store cost); it loses money (−₹21.52/order, −₹6,31,513 total) because the fixed store cost is spread over too few orders.** Bengaluru (45.0 orders/store-night) is close to enough volume (46.6 needed); Gurugram (23.4) and Hyderabad (22.6) would need roughly double (+105%). Night volume fell 10.3% from Week 1 to Week 8.
- **Free delivery does not pay for itself:** +14.85% cumulative night orders/user, **−₹12.48/user** night variable margin (95% CI: −₹14.16 to −₹10.80), lift faded from **+36.6% (W1) → −0.03% (W8)**, conversion flat (21.53% vs 21.18%, p = 0.38).
- **Bonus highlights:** No detectable day-order spillover (causal ITT +0.033/user, p = 0.28; obs. DiD −0.053, p = 0.09); damped-trend 4-week forecast beats naive (**2.52% vs 3.06% MAPE**) and projects **~−₹85k/week** at current fees; safe read-only **Ask the Data** SQL tab (8/8 verified checks, zero external APIs).
- **Recommendation:** Restore the ₹25 night fee via a staged step-back with a 10% holdout; keep Bengaluru and Mumbai open; pause expansion and pilot leaner hours/hubs in Gurugram and Hyderabad.

## Folder Map
```text
├── README.md
├── requirements.txt
├── .gitignore
├── src/                        # Reproducible Python pipeline (relative paths only)
│   ├── clean.py                # Step 1: audit, clean, build SQLite DB
│   ├── run_sql_checks.py       # Step 2: execute & verify sql/q01..q12.sql
│   ├── unit_economics.py       # Step 3: waterfalls, break-even, sensitivities
│   ├── experiment_readout.py   # Step 4: SRM, Welch/bootstrap/cluster tests, novelty, MDE
│   ├── build_dashboard_fact.py # Step 5: build compact parquet for Streamlit Cloud
│   └── build_report_exports.py # Step 7: export report.md -> HTML, DOCX, PDF
├── sql/                        # Independent SQLite verification queries
│   ├── q01.sql ... q12.sql     # The 12 business questions
│   ├── ue_01 ... ue_07.sql     # Unit economics waterfalls & sensitivities
│   └── exp_01 ... exp_02.sql   # Experiment user table & weekly novelty
├── vercel_site/                # Zero-lag static Vercel dashboard (deployed live!)
│   ├── index.html              # Christmas theme, live filters, 5 tabs, 49/49 checks
│   ├── vercel.json
│   └── data/cube.json          # Compact pre-aggregated analytics cube (304 KB)
├── dashboard/                  # Self-contained Streamlit Community Cloud app
│   ├── .streamlit/config.toml  # Christmas red/white/gold base theme
│   ├── app.py                  # 5 tabs, pure-CSS animations, 49/49 live checks
│   ├── ask_engine.py           # Zero-API read-only SQLite Ask-the-Data engine
│   ├── requirements.txt
│   ├── README.md
│   └── data/orders_fact.parquet (10.44 MB) + summary CSVs
└── outputs/                    # Verified tables, CFO memo, report, walkthrough prep
    ├── answer_table.csv
    ├── data_quality_table.csv
    ├── unit_economics/
    ├── experiment/
    ├── cfo_memo.pdf / .md
    ├── report.pdf / .docx / .md
    └── walkthrough_prep.md
```

## Answer Table (Verified Independently in Python & SQLite)

| Q | Question | Answer | SQL File |
| :- | :--- | :--- | :--- |
| Q1 | Delivered orders after cleaning (16 weeks) | **316,981** | `sql/q01.sql` |
| Q2 | Net GMV by city since launch (ranked) | **Bengaluru (₹3.21 cr) > Mumbai (₹2.92 cr) > Gurugram (₹1.70 cr) > Hyderabad (₹1.68 cr)** | `sql/q02.sql` |
| Q3 | Night order share since launch (%) | **16.89%** (29,343 / 173,726) | `sql/q03.sql` |
| Q4 | AOV (gross GMV) since launch | **Night ₹475.08 \| Day ₹575.30** | `sql/q04.sql` |
| Q5 | On-time % since launch *(15m night vs 10m day SLA)* | **Night 80.31% \| Day 66.58%** | `sql/q05.sql` |
| Q6 | Contribution margin / order since launch | **Night −₹21.52 \| Day +₹97.17** *(total night −₹6,31,513.43)* | `sql/q06.sql` |
| Q7 | City with most negative CM / night order | **Hyderabad (−₹52.14)** | `sql/q07.sql` |
| Q8 | Night repeat rate (≥2 / ≥1 night order) | **85.72%** (7,687 / 8,968) | `sql/q08.sql` |
| Q9 | Refund rate (% of GMV) since launch | **Night 2.72% \| Day 1.81%** *(joined by `parent_order_id`)* | `sql/q09.sql` |
| Q10 | Duplicate order rows removed | **3,702** | `sql/q10.sql` |
| Q11 | Raw rows stamped in UTC | **102,224** | `sql/q11.sql` |
| Q12 | Experiment night orders / user & lift | **Free 0.7467 vs Control 0.6501 (+14.85% lift)** | `sql/q12.sql` |

## Reproduce from Scratch on Windows (PowerShell)

### Option A — Launch the Dashboard Immediately (no raw zip needed)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r dashboard\requirements.txt
streamlit run dashboard\app.py
```

### Option B — Full Pipeline Reproduction (from raw dataset zip)
1. Download the dataset zip from `[DATASET URL]` and extract it into `data_extracted/` at the repo root (so `data_extracted\orders.csv` exists).
2. Run:
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python src\clean.py
python src\run_sql_checks.py
python src\unit_economics.py
python src\experiment_readout.py
python src\build_dashboard_fact.py
python src\build_report_exports.py
streamlit run dashboard\app.py
```

## Notes
- Raw `orders.csv` and the dataset zip are intentionally excluded via `.gitignore`; `dashboard/data/orders_fact.parquet` (10.44 MB) is committed so Streamlit Community Cloud opens instantly.
- All Python scripts use `Path(__file__).resolve().parent.parent` relative paths with no hardcoded absolute paths.
