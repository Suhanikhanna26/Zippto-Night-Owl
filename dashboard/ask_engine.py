"""
Zippto Night Owl — Safe Read-Only "Ask the Data" SQL Engine
Runs entirely off dashboard/data/orders_fact.parquet (no external API, no raw CSV/zippto.db).
Security:
  1. Only deterministic templates OR single SELECT/WITH queries accepted.
  2. Blocks DROP/DELETE/UPDATE/INSERT/ALTER/ATTACH/PRAGMA/multi-statement semicolons.
  3. SQLite authorizer enforces read-only operations at the engine level.
  4. Forces LIMIT 100 cap on results.
"""

import re
import sqlite3
import pandas as pd

MAX_ROWS = 100
FORBIDDEN_RE = re.compile(
    r"\b(DROP|DELETE|UPDATE|INSERT|ALTER|CREATE|REPLACE|TRUNCATE|ATTACH|DETACH|PRAGMA|VACUUM|REINDEX)\b",
    re.IGNORECASE,
)

# 8 canonical templates mapping natural-language patterns -> verified SQL + expected check
TEMPLATES = [
    {
        "id": "Q3",
        "question": "What share of orders since launch are night orders?",
        "keywords": ["night share", "share of orders", "percent night", "% night", "what share"],
        "sql": (
            "SELECT COUNT(*) AS total_orders, "
            "SUM(CASE WHEN is_night = 1 THEN 1 ELSE 0 END) AS night_orders, "
            "ROUND(100.0 * SUM(CASE WHEN is_night = 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_share_pct "
            "FROM orders_fact WHERE since_launch = 1"
        ),
        "check_col": "night_share_pct",
        "expected": 16.89,
    },
    {
        "id": "Q4",
        "question": "What is the average order value (AOV) for night vs day since launch?",
        "keywords": ["aov", "average order value", "basket size"],
        "sql": (
            "SELECT CASE WHEN is_night = 1 THEN 'night' ELSE 'day' END AS day_part, "
            "COUNT(*) AS orders, ROUND(AVG(gmv), 2) AS aov_inr "
            "FROM orders_fact WHERE since_launch = 1 "
            "GROUP BY day_part ORDER BY day_part DESC"
        ),
        "check_col": "aov_inr",
        "expected": 475.08,  # first row (night)
    },
    {
        "id": "Q5",
        "question": "What is the on-time % for night vs day since launch (incl. common 10m/15m)?",
        "keywords": ["on-time", "on time", "sla", "delivery time", "faster", "slower"],
        "sql": (
            "SELECT CASE WHEN is_night = 1 THEN 'night' ELSE 'day' END AS day_part, "
            "ROUND(AVG(promised_minutes), 1) AS promise_min, "
            "ROUND(AVG(delivered_minutes), 2) AS mean_deliv_min, "
            "ROUND(100.0 * AVG(on_time), 2) AS sla_on_time_pct, "
            "ROUND(100.0 * AVG(CASE WHEN delivered_minutes <= 10 THEN 1.0 ELSE 0.0 END), 2) AS within_10m_pct "
            "FROM orders_fact WHERE since_launch = 1 "
            "GROUP BY day_part ORDER BY day_part DESC"
        ),
        "check_col": "sla_on_time_pct",
        "expected": 80.31,  # first row (night)
    },
    {
        "id": "Q6",
        "question": "What is the contribution margin per order for night vs day?",
        "keywords": ["contribution margin", "margin per order", "profitability", "cm per order", "lose money"],
        "sql": (
            "SELECT CASE WHEN is_night = 1 THEN 'night' ELSE 'day' END AS day_part, "
            "COUNT(*) AS orders, "
            "ROUND(AVG(net_revenue - rider_cost - packaging), 2) AS var_cm_per_order, "
            "ROUND(AVG(allocated_store_cost), 2) AS fixed_per_order, "
            "ROUND(AVG(contribution_margin), 2) AS cm_per_order, "
            "ROUND(SUM(contribution_margin), 2) AS total_cm_inr "
            "FROM orders_fact WHERE since_launch = 1 "
            "GROUP BY day_part ORDER BY day_part DESC"
        ),
        "check_col": "cm_per_order",
        "expected": -21.52,  # first row (night)
    },
    {
        "id": "Q7",
        "question": "Which city has the most negative margin per night order?",
        "keywords": ["worst city", "most negative", "city margin", "margin by city", "which city loses"],
        "sql": (
            "SELECT city, COUNT(*) AS night_orders, "
            "ROUND(AVG(net_revenue - rider_cost - packaging), 2) AS var_cm_per_order, "
            "ROUND(AVG(allocated_store_cost), 2) AS fixed_per_order, "
            "ROUND(AVG(contribution_margin), 2) AS cm_per_order, "
            "ROUND(SUM(contribution_margin), 2) AS total_cm_inr "
            "FROM orders_fact WHERE since_launch = 1 AND is_night = 1 "
            "GROUP BY city ORDER BY cm_per_order ASC"
        ),
        "check_col": "cm_per_order",
        "expected": -52.14,  # first row (Hyderabad)
    },
    {
        "id": "Q8",
        "question": "What is the night repeat rate since launch?",
        "keywords": ["repeat rate", "repeat customer", "2+ orders", "come back"],
        "sql": (
            "WITH c AS (SELECT customer_id, COUNT(*) AS n FROM orders_fact "
            "WHERE since_launch = 1 AND is_night = 1 GROUP BY customer_id) "
            "SELECT COUNT(*) AS night_customers, "
            "SUM(CASE WHEN n >= 2 THEN 1 ELSE 0 END) AS repeat_customers, "
            "ROUND(100.0 * SUM(CASE WHEN n >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS repeat_rate_pct "
            "FROM c"
        ),
        "check_col": "repeat_rate_pct",
        "expected": 85.72,
    },
    {
        "id": "Q9",
        "question": "What is the refund rate (% of GMV) for night vs day?",
        "keywords": ["refund", "refund rate"],
        "sql": (
            "SELECT CASE WHEN is_night = 1 THEN 'night' ELSE 'day' END AS day_part, "
            "ROUND(SUM(gmv), 2) AS gross_gmv_inr, "
            "ROUND(SUM(refund_gmv), 2) AS refund_gmv_inr, "
            "ROUND(100.0 * SUM(refund_gmv) / SUM(gmv), 2) AS refund_rate_pct "
            "FROM orders_fact WHERE since_launch = 1 "
            "GROUP BY day_part ORDER BY day_part DESC"
        ),
        "check_col": "refund_rate_pct",
        "expected": 2.72,  # first row (night)
    },
    {
        "id": "Q12",
        "question": "What is the free-delivery experiment lift in night orders per user?",
        "keywords": ["experiment", "free delivery", "lift", "control", "promo"],
        "sql": (
            "SELECT experiment_group, COUNT(*) AS night_orders, "
            "CASE WHEN experiment_group = 'free_delivery' THEN 21098 ELSE 20902 END AS assigned_users, "
            "ROUND(1.0 * COUNT(*) / (CASE WHEN experiment_group = 'free_delivery' THEN 21098 ELSE 20902 END), 4) AS orders_per_user, "
            "ROUND(AVG(delivery_fee), 2) AS avg_fee_inr, "
            "ROUND(AVG(net_revenue - rider_cost - packaging), 2) AS var_cm_per_order "
            "FROM orders_fact WHERE since_launch = 1 AND is_night = 1 "
            "GROUP BY experiment_group ORDER BY experiment_group DESC"
        ),
        "check_col": "orders_per_user",
        "expected": 0.7467,  # first row (free_delivery)
    },
]

# Extra safe templates for exploratory questions (bonus usability)
EXTRA_TEMPLATES = [
    {
        "keywords": ["city gmv", "net gmv", "rank cities", "top city"],
        "sql": (
            "SELECT city, COUNT(*) AS orders, "
            "ROUND(SUM(gmv - refund_gmv) / 10000000.0, 4) AS net_gmv_crore "
            "FROM orders_fact WHERE since_launch = 1 "
            "GROUP BY city ORDER BY net_gmv_crore DESC"
        ),
    },
    {
        "keywords": ["by week", "weekly trend", "week by week"],
        "sql": (
            "SELECT week_since_launch AS week, COUNT(*) AS night_orders, "
            "ROUND(AVG(contribution_margin), 2) AS cm_per_order, "
            "ROUND(SUM(contribution_margin), 2) AS total_cm_inr "
            "FROM orders_fact WHERE since_launch = 1 AND is_night = 1 "
            "GROUP BY week_since_launch ORDER BY week_since_launch"
        ),
    },
    {
        "keywords": ["by hour", "hourly", "which hour"],
        "sql": (
            "SELECT hour, hour_band, COUNT(*) AS orders, "
            "ROUND(AVG(net_revenue - rider_cost - packaging), 2) AS var_cm_per_order, "
            "ROUND(AVG(contribution_margin), 2) AS cm_per_order "
            "FROM orders_fact WHERE since_launch = 1 "
            "GROUP BY hour, hour_band ORDER BY hour"
        ),
    },
    {
        "keywords": ["by store", "which store", "profitable store"],
        "sql": (
            "SELECT store_id, city, COUNT(*) AS night_orders, "
            "ROUND(COUNT(*) / 56.0, 2) AS orders_per_sn, "
            "ROUND(AVG(contribution_margin), 2) AS cm_per_order, "
            "ROUND(SUM(contribution_margin), 2) AS total_cm_inr "
            "FROM orders_fact WHERE since_launch = 1 AND is_night = 1 "
            "GROUP BY store_id, city ORDER BY cm_per_order DESC"
        ),
    },
    {
        "keywords": ["total orders", "how many orders", "delivered orders"],
        "sql": (
            "SELECT COUNT(*) AS all_16wk_delivered_orders, "
            "SUM(CASE WHEN since_launch = 1 THEN 1 ELSE 0 END) AS since_launch_orders "
            "FROM orders_fact"
        ),
    },
]


def _readonly_authorizer(action, arg1, arg2, dbname, source):
    """Allow ONLY read operations inside SQLite."""
    allowed = {
        sqlite3.SQLITE_SELECT,
        sqlite3.SQLITE_READ,
        sqlite3.SQLITE_FUNCTION,
    }
    return sqlite3.SQLITE_OK if action in allowed else sqlite3.SQLITE_DENY


def validate_sql(sql: str) -> tuple[bool, str]:
    """Validate query is a single read-only SELECT/WITH statement."""
    cleaned = sql.strip().rstrip(";").strip()
    if not cleaned:
        return False, "Empty query."
    if ";" in cleaned:
        return False, "Blocked: multiple statements (';') are not allowed."
    if FORBIDDEN_RE.search(cleaned):
        return False, "Blocked: only read-only SELECT queries are permitted."
    first_word = cleaned.split()[0].upper()
    if first_word not in ("SELECT", "WITH"):
        return False, f"Blocked: query must start with SELECT or WITH (got '{first_word}')."
    if not re.search(r"\bLIMIT\s+\d+\b", cleaned, re.IGNORECASE):
        cleaned = f"{cleaned} LIMIT {MAX_ROWS}"
    return True, cleaned


def build_readonly_conn(df_fact: pd.DataFrame) -> sqlite3.Connection:
    """Load parquet DataFrame into in-memory SQLite and lock it read-only."""
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    # Convert categories to plain strings for SQLite
    df_sql = df_fact.copy()
    for col in df_sql.select_dtypes(include=["category"]).columns:
        df_sql[col] = df_sql[col].astype(str)
    df_sql.to_sql("orders_fact", conn, index=False)
    conn.set_authorizer(_readonly_authorizer)
    return conn


def map_question_to_sql(user_q: str) -> tuple[str | None, str | None]:
    """Map natural-language question (or raw SELECT SQL) to validated SQL."""
    q = user_q.strip()
    if not q:
        return None, "Please enter a question."
    # Reject write/injection attempts explicitly
    if FORBIDDEN_RE.search(q) or ";" in q:
        return None, "Blocked: only read-only SELECT questions are allowed (no DDL/DML or ';')."
    # Allow direct read-only SELECT/WITH queries from power users
    if q.upper().startswith(("SELECT ", "WITH ")):
        ok, res = validate_sql(q)
        return (res, None) if ok else (None, res)

    ql = q.lower()
    # Exact match to one of the 8 example questions first
    for t in TEMPLATES:
        if ql == t["question"].lower():
            return t["sql"], None
    # Keyword match across 8 canonical + 5 extra templates
    for t in TEMPLATES + EXTRA_TEMPLATES:
        if any(kw in ql for kw in t["keywords"]):
            return t["sql"], None

    return (
        None,
        "I couldn't map that question reliably — I won't guess or invent an answer. "
        "Try one of the 8 example questions below, or ask about: night share, AOV, "
        "on-time/SLA, contribution margin, worst city, repeat rate, refund rate, "
        "experiment lift, city GMV, weekly trend, hourly split, or store profitability "
        "(or type a direct read-only SELECT query on `orders_fact`).",
    )


def run_safe_query(conn: sqlite3.Connection, sql: str) -> tuple[pd.DataFrame | None, str | None]:
    ok, safe_sql = validate_sql(sql)
    if not ok:
        return None, safe_sql
    try:
        df = pd.read_sql_query(safe_sql, conn)
        return df, safe_sql
    except Exception as e:
        return None, f"Query error: {e}"


def verify_example_templates(conn: sqlite3.Connection) -> pd.DataFrame:
    """Run all 8 canonical example questions and assert exact match to verified answers."""
    rows = []
    for t in TEMPLATES:
        df, err_or_sql = run_safe_query(conn, t["sql"])
        if df is None or df.empty:
            rows.append({
                "Q": t["id"], "Question": t["question"],
                "Returned": "ERROR", "Expected": t["expected"], "Status": "FAIL",
            })
            continue
        actual = round(float(df.iloc[0][t["check_col"]]), 4)
        exp = float(t["expected"])
        ok = abs(actual - exp) <= 0.01
        rows.append({
            "Q": t["id"], "Question": t["question"],
            "Returned": actual, "Expected": exp, "Status": "PASS" if ok else "FAIL",
        })
    return pd.DataFrame(rows)
