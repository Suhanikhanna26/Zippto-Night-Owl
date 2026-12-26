"""
Zippto Night Owl — Step 2: Execute & verify sql/q01.sql ... sql/q12.sql against SQLite DB.
"""

from pathlib import Path
import json
import sqlite3
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "outputs" / "data_cleaned" / "zippto.db"
SQL_DIR = ROOT / "sql"
OUT_DIR = ROOT / "outputs"


def main():
    conn = sqlite3.connect(DB_PATH)
    results = {}

    for i in range(1, 13):
        fname = f"q{i:02d}.sql"
        path = SQL_DIR / fname
        query = path.read_text(encoding="utf-8")
        df = pd.read_sql_query(query, conn)
        print(f"\n=== {fname} ===")
        print(df.to_string(index=False))
        results[fname] = df.to_dict(orient="records")

    conn.close()

    with open(OUT_DIR / "sql_verification_results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    # Also build summary answer_table.csv
    q1 = results["q01.sql"][0]
    q2 = results["q02.sql"]
    q3 = results["q03.sql"][0]
    q4 = {r["day_part"]: r for r in results["q04.sql"]}
    q5 = {r["day_part"]: r for r in results["q05.sql"]}
    q6 = {r["day_part"]: r for r in results["q06.sql"]}
    q7 = results["q07.sql"]
    q8 = results["q08.sql"][0]
    q9 = {r["day_part"]: r for r in results["q09.sql"]}
    q10 = results["q10.sql"][0]
    q11 = results["q11.sql"][0]
    q12 = {r["experiment_group"]: r for r in results["q12.sql"]}

    answer_rows = [
        ("Q1", "Delivered orders after cleaning (16 weeks)", f"{q1['delivered_orders']:,}", "sql/q01.sql"),
        (
            "Q2",
            "Net GMV by city since launch (ranked)",
            " > ".join(f"{r['city']} (Rs {r['net_gmv_crore']:.2f} cr)" for r in q2),
            "sql/q02.sql",
        ),
        ("Q3", "Night order share since launch (%)", f"{q3['night_order_share_pct']:.2f}% ({q3['night_orders']:,} / {q3['total_orders_since_launch']:,})", "sql/q03.sql"),
        ("Q4", "Average order value (GMV) since launch", f"Night Rs {q4['night']['aov_gmv_inr']:.2f} | Day Rs {q4['day']['aov_gmv_inr']:.2f}", "sql/q04.sql"),
        ("Q5", "On-time % since launch", f"Night {q5['night']['on_time_pct']:.2f}% | Day {q5['day']['on_time_pct']:.2f}%", "sql/q05.sql"),
        ("Q6", "Contribution margin per order since launch", f"Night Rs {q6['night']['cm_per_order_inr']:.2f} | Day Rs +{q6['day']['cm_per_order_inr']:.2f}", "sql/q06.sql"),
        ("Q7", "City with most negative CM per night order", f"{q7[0]['city']} (Rs {q7[0]['cm_per_night_order_inr']:.2f})", "sql/q07.sql"),
        ("Q8", "Night repeat rate (>=2 orders / >=1 order)", f"{q8['night_repeat_rate_pct']:.2f}% ({q8['repeat_customers_2plus']:,} / {q8['night_customers_1plus']:,})", "sql/q08.sql"),
        ("Q9", "Refund rate (% of GMV) since launch", f"Night {q9['night']['refund_rate_gmv_pct']:.2f}% | Day {q9['day']['refund_rate_gmv_pct']:.2f}%", "sql/q09.sql"),
        ("Q10", "Duplicate order rows removed", f"{q10['duplicate_rows_removed']:,}", "sql/q10.sql"),
        ("Q11", "Raw rows stamped in UTC", f"{q11['utc_raw_rows_ends_z']:,}", "sql/q11.sql"),
        (
            "Q12",
            "Experiment night orders/assigned user & lift",
            f"Free {q12['free_delivery']['orders_per_assigned_user']:.4f} vs Control {q12['control']['orders_per_assigned_user']:.4f} (+{q12['free_delivery']['lift_pct_free_vs_control']:.2f}% lift)",
            "sql/q12.sql",
        ),
    ]
    ans_df = pd.DataFrame(answer_rows, columns=["q_num", "question", "answer", "sql_file"])
    ans_df.to_csv(OUT_DIR / "answer_table.csv", index=False)
    print(f"\nSaved {OUT_DIR / 'answer_table.csv'} and {OUT_DIR / 'sql_verification_results.json'}")


if __name__ == "__main__":
    main()
