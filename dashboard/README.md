# Zippto Night Owl — Streamlit Dashboard

Self-contained executive dashboard for Zippto's 10-minute grocery delivery "Night Owl" case study.
Opens without login and matches the verified SQL answer table (`Q1–Q12`) automatically.

## Contents
- `app.py` — Streamlit app (Overview & Waterfall, City→Store→Hour Drill-Down, Experiment Readout, Auto-Reconciliation)
- `requirements.txt` — Minimal pinned dependencies
- `data/orders_fact.parquet` — Compact cleaned order-level fact table (316,981 rows, ~10 MB)
- `data/*.csv` — Experiment readout, break-even, and data-quality reference tables

## Run Locally on Windows (PowerShell)
```powershell
cd dashboard
pip install -r requirements.txt
streamlit run app.py
```
The dashboard opens automatically at `http://localhost:8501`.

*(To rebuild `data/orders_fact.parquet` from the cleaned SQLite DB, run `python src/build_dashboard_fact.py` from the repo root.)*

## Deploy to Streamlit Community Cloud (Free, Public, No Login)
1. Push this repo (make sure `dashboard/` and `dashboard/data/` are committed — the parquet file is well under GitHub's 100 MB limit and Streamlit's 50 MB target).
2. Go to https://share.streamlit.io and sign in with GitHub.
3. Click **New app** and select:
   - **Repository:** `<your-username>/<your-repo>`
   - **Branch:** `main`
   - **Main file path:** `dashboard/app.py`
4. Click **Deploy!** — your app URL will open publicly with no login required.

## Notes & Caveats
- **On-time % SLA caveat:** Night promises **15 min** delivery vs **10 min** for day orders.
- **Default filters:** Since launch (`2026-09-28` to `2026-11-22 IST`), all cities, all hour bands, all launch weeks (W1–W8), both experiment groups.
- **Fixed store cost:** Q6 city-level allocation (₹2,300 × 4 night-enabled stores × 56 nights = ₹5,15,200 per city spread across that city's delivered night orders).
