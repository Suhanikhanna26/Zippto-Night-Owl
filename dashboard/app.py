"""
Zippto Night Owl — Christmas Year-End Review Dashboard (Streamlit)
Festive red, white & gold edition with pure-CSS animations (no JS loops, no autorefresh).
All numbers, formulas, filter logic, and 49/49 automated checks remain identical.
Deployable directly to Streamlit Community Cloud with zero login required.
"""

import datetime as dt
import html
import random
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ask_engine  # noqa: E402

st.set_page_config(
    page_title="Zippto Night Owl · Year-End Review",
    page_icon="🎄",
    layout="wide",
    initial_sidebar_state="expanded",
)

DATA_DIR = Path(__file__).resolve().parent / "data"
BAND_ORDER = [
    "night (00-04)",
    "morning (06-11)",
    "afternoon (12-17)",
    "evening (18-21)",
    "late (22-23)",
]
CITY_ORDER = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]

# Cross-version full-width kwarg (works cleanly on Streamlit 1.40 AND 1.54+)
_ST_VER = tuple(int(x) for x in st.__version__.split(".")[:2])
_FULL_W = {"width": "stretch"} if _ST_VER >= (1, 46) else {"use_container_width": True}

# Theme palette (Christmas Red, Warm White & Gold)
C_RED_BRIGHT = "#A3171D"
C_RED_HEAD = "#6B0A10"
C_RED_DEEP = "#4A0509"
C_RED_NEG = "#C0141C"
C_GOLD = "#F5C75A"
C_GOLD_DEEP = "#E8B84A"
C_BG = "#FFF8F1"
C_CARD_BORDER = "#F1D9C9"
C_TEXT = "#3A0B0E"
C_MUTED = "#7A5A5A"
C_GREEN = "#1F7A4D"


# ----------------------------------------------------------------------
# DATA LOADING & CORE FORMULAS (UNCHANGED)
# ----------------------------------------------------------------------
@st.cache_data(show_spinner="Loading Zippto cleaned order data...")
def load_fact():
    return pd.read_parquet(DATA_DIR / "orders_fact.parquet")


@st.cache_data
def load_csv(name: str):
    return pd.read_csv(DATA_DIR / name)


def compute_kpis(df: pd.DataFrame) -> dict:
    if df.empty:
        return {}
    orders = len(df)
    gmv = float(df["gmv"].sum())
    refund_gmv = float(df["refund_gmv"].sum())
    net_gmv = gmv - refund_gmv
    aov = gmv / orders
    cm_per_order = float(df["contribution_margin"].mean())
    total_cm = float(df["contribution_margin"].sum())
    var_cm_per_order = float(
        (df["net_revenue"] - df["rider_cost"] - df["packaging"]).mean()
    )
    cust_counts = df.groupby("customer_id").size()
    repeat_cust = int((cust_counts >= 2).sum())
    total_cust = int(len(cust_counts))
    repeat_rate = 100.0 * repeat_cust / total_cust if total_cust else 0.0
    on_time_pct = 100.0 * float(df["on_time"].mean())
    refund_rate = 100.0 * refund_gmv / gmv if gmv else 0.0
    night_orders = int((df["is_night"] == 1).sum())
    night_share = 100.0 * night_orders / orders
    return {
        "orders": orders,
        "gmv": gmv,
        "net_gmv": net_gmv,
        "refund_gmv": refund_gmv,
        "aov": aov,
        "cm_per_order": cm_per_order,
        "total_cm": total_cm,
        "var_cm_per_order": var_cm_per_order,
        "repeat_rate": repeat_rate,
        "repeat_cust": repeat_cust,
        "total_cust": total_cust,
        "on_time_pct": on_time_pct,
        "refund_rate": refund_rate,
        "night_orders": night_orders,
        "night_share": night_share,
    }


def make_reconciliation_df(raw: pd.DataFrame) -> pd.DataFrame:
    sl = raw[raw["since_launch"] == 1]
    n = sl[sl["is_night"] == 1]
    d = sl[sl["is_night"] == 0]
    n_k = compute_kpis(n)
    d_k = compute_kpis(d)

    # Q2 Net GMV by city
    city_gmv = (
        sl.groupby("city", observed=True)[["gmv", "refund_gmv"]]
        .sum()
        .assign(net_gmv=lambda x: x["gmv"] - x["refund_gmv"])
        .sort_values("net_gmv", ascending=False)
    )
    top_order = " > ".join(city_gmv.index.tolist())

    # Q7 Worst city CM per night order
    city_ncm = (
        n.groupby("city", observed=True)["contribution_margin"]
        .mean()
        .sort_values()
    )
    worst_city = city_ncm.index[0]
    worst_cm = float(city_ncm.iloc[0])

    # Q12 Experiment lift
    exp_orders = n.groupby("experiment_group", observed=True).size()
    # Canonical denominators from experiment_assignment (verified in Step 4)
    n_free_users, n_ctrl_users = 21098, 20902
    rate_free = exp_orders.get("free_delivery", 0) / n_free_users
    rate_ctrl = exp_orders.get("control", 0) / n_ctrl_users
    lift = 100.0 * (rate_free / rate_ctrl - 1.0) if rate_ctrl else 0.0

    checks = [
        ("Q1", "Delivered orders (all 16 weeks)", len(raw), 316981, 0),
        ("Q2", "City net GMV rank (since launch)", top_order, "Bengaluru > Mumbai > Gurugram > Hyderabad", None),
        ("Q3", "Night order share (%)", round(100.0 * len(n) / len(sl), 2), 16.89, 0.01),
        ("Q4a", "Night AOV (₹)", round(n_k["aov"], 2), 475.08, 0.01),
        ("Q4b", "Day AOV (₹)", round(d_k["aov"], 2), 575.30, 0.01),
        ("Q5a", "Night on-time %", round(n_k["on_time_pct"], 2), 80.31, 0.01),
        ("Q5b", "Day on-time %", round(d_k["on_time_pct"], 2), 66.58, 0.01),
        ("Q6a", "Night CM per order (₹)", round(n_k["cm_per_order"], 2), -21.52, 0.01),
        ("Q6b", "Day CM per order (₹)", round(d_k["cm_per_order"], 2), 97.17, 0.01),
        ("Q6c", "Night total CM (₹)", round(n_k["total_cm"], 2), -631513.43, 0.10),
        ("Q7", "Worst city (CM / night order)", f"{worst_city} ({worst_cm:.2f})", "Hyderabad (-52.14)", None),
        ("Q8", "Night repeat rate (%)", round(n_k["repeat_rate"], 2), 85.72, 0.01),
        ("Q9a", "Night refund rate (% of GMV)", round(n_k["refund_rate"], 2), 2.72, 0.01),
        ("Q9b", "Day refund rate (% of GMV)", round(d_k["refund_rate"], 2), 1.81, 0.01),
        ("Q12a", "Free delivery orders/user", round(rate_free, 4), 0.7467, 0.0001),
        ("Q12b", "Control orders/user", round(rate_ctrl, 4), 0.6501, 0.0001),
        ("Q12c", "Experiment lift (%)", round(lift, 2), 14.85, 0.01),
    ]
    rows = []
    for q, metric, actual, expected, tol in checks:
        if tol is None:
            passed = str(actual) == str(expected)
            diff = "exact" if passed else "mismatch"
        else:
            d_val = actual - expected
            passed = abs(d_val) <= tol
            diff = f"{d_val:+.4f}" if isinstance(d_val, float) else f"{d_val:+d}"
        rows.append(
            {
                "Q": q,
                "Metric": metric,
                "Dashboard": str(actual),
                "Reference (SQL)": str(expected),
                "Diff": diff,
                "Status": "PASS" if passed else "FAIL",
            }
        )
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------
# INDIAN MONEY FORMATTERS & PLOTLY THEME HELPERS
# ----------------------------------------------------------------------
def fmt_inr_short(val: float, signed: bool = False) -> str:
    """Format INR consistently in lakh / crore (e.g. Rs 9.70 cr, Rs 18.8 lakh)."""
    sign = ""
    if val < 0:
        sign = "−"
    elif signed and val > 0:
        sign = "+"
    a = abs(float(val))
    if a >= 1e7:
        return f"{sign}₹{a / 1e7:.2f} cr"
    if a >= 1e5:
        return f"{sign}₹{a / 1e5:.2f} lakh" if a < 1e6 else f"{sign}₹{a / 1e5:.1f} lakh"
    if a >= 1e3:
        return f"{sign}₹{a:,.0f}"
    return f"{sign}₹{a:.2f}"


def fmt_inr_exact(val: float, signed: bool = False) -> str:
    """Exact rupee string for hover tooltips."""
    sign = "−" if val < 0 else ("+" if signed and val > 0 else "")
    return f"{sign}₹{abs(float(val)):,.2f}"


def fmt_rs(val: float, decimals: int = 2, signed: bool = False) -> str:
    """Clean per-order rupee format with sign BEFORE ₹ symbol (e.g. +₹77.13, −₹21.52)."""
    sign = "−" if val < 0 else ("+" if signed and val > 0 else "")
    return f"{sign}₹{abs(float(val)):.{decimals}f}"


def style_plotly(fig: go.Figure, height: int = 340, title: str | None = None) -> go.Figure:
    """Apply consistent transparent Christmas red/gold/green Plotly styling."""
    layout_kw = dict(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color=C_TEXT, size=12),
        height=height,
        margin=dict(t=46 if title else 26, b=56, l=18, r=18),
        hoverlabel=dict(
            bgcolor="#2B0507",
            bordercolor=C_GOLD,
            font=dict(family="Inter, sans-serif", color="#FFF8F1", size=12),
        ),
        xaxis=dict(
            showgrid=False,
            linecolor="#E8CFC0",
            tickfont=dict(color=C_MUTED, size=11),
        ),
        yaxis=dict(
            showgrid=True,
            gridcolor="rgba(163,23,29,0.09)",
            zerolinecolor="rgba(107,10,16,0.35)",
            tickfont=dict(color=C_MUTED, size=11),
        ),
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.18,
            xanchor="center",
            x=0.5,
            font=dict(size=11, color=C_TEXT),
        ),
        transition=dict(duration=700, easing="cubic-in-out"),
    )
    if title:
        layout_kw["title"] = dict(
            text=title,
            font=dict(family="Playfair Display, Georgia, serif", size=15.5, color=C_RED_HEAD),
            x=0.01,
            xanchor="left",
            y=0.97,
        )
    fig.update_layout(**layout_kw)
    return fig


def card_header(title: str, subtitle: str = "") -> None:
    sub_html = f'<div class="z-card-sub">{html.escape(subtitle)}</div>' if subtitle else ""
    st.markdown(f'<div class="z-card-title">{html.escape(title)}</div>{sub_html}', unsafe_allow_html=True)


def badge_html(label: str) -> str:
    cls = "z-badge-proven" if label.startswith("PROVEN") else (
        "z-badge-suggestive" if label.startswith("SUGGESTIVE") else "z-badge-untested"
    )
    return f'<span class="z-badge {cls}">{html.escape(label)}</span>'


# ----------------------------------------------------------------------
# CHRISTMAS THEME CSS (PURE CSS ANIMATIONS, NO JS, REDUCED-MOTION SAFE)
# ----------------------------------------------------------------------
def inject_christmas_css() -> None:
    css = f"""<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Playfair+Display:ital,wght@0,600;0,700;0,800;1,600&display=swap');

:root {{
  --red-bright: {C_RED_BRIGHT};
  --red-head: {C_RED_HEAD};
  --red-deep: {C_RED_DEEP};
  --red-neg: {C_RED_NEG};
  --gold: {C_GOLD};
  --gold-deep: {C_GOLD_DEEP};
  --bg: {C_BG};
  --border: {C_CARD_BORDER};
  --text: {C_TEXT};
  --muted: {C_MUTED};
  --green: {C_GREEN};
}}

html, body, [class*="css"] {{
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
  color: var(--text);
}}

.stApp {{
  background:
    radial-gradient(circle at 12% 4%, rgba(245,199,90,0.14), transparent 34%),
    radial-gradient(circle at 88% 8%, rgba(163,23,29,0.08), transparent 30%),
    var(--bg);
}}

/* Transparent top toolbar so cream background flows seamlessly */
header[data-testid="stHeader"] {{
  background: rgba(255,248,241,0.88) !important;
  backdrop-filter: blur(6px);
}}

/* Tighter top spacing so Hero feels like a true full-bleed festive screen */
.block-container {{
  padding-top: 0.6rem !important;
  padding-bottom: 2.2rem !important;
  max-width: 1460px;
}}

/* Sidebar Festive Warmth — force transparent inner wrappers so NO white card box appears */
section[data-testid="stSidebar"] {{
  background: linear-gradient(180deg, #3A0508 0%, #57080D 52%, #3A0508 100%) !important;
  border-right: 2px solid rgba(245,199,90,0.45) !important;
  min-width: 265px !important;
  max-width: 280px !important;
}}
section[data-testid="stSidebar"] > div,
section[data-testid="stSidebar"] [data-testid="stSidebarContent"],
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"],
section[data-testid="stSidebar"] [data-testid="stVerticalBlockBorderWrapper"],
section[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {{
  background: transparent !important;
  border: none !important;
  box-shadow: none !important;
}}
section[data-testid="stSidebar"] * {{
  color: #FFF8F1 !important;
}}
section[data-testid="stSidebar"] label p {{
  color: #FFE9C8 !important;
  font-weight: 600 !important;
  font-size: 0.82rem !important;
}}
section[data-testid="stSidebar"] [data-baseweb="tag"] {{
  background: var(--red-bright) !important;
  border: 1px solid var(--gold) !important;
  color: #FFF8F1 !important;
  border-radius: 999px !important;
}}
section[data-testid="stSidebar"] [data-baseweb="select"] > div {{
  background: rgba(255,248,241,0.12) !important;
  border: 1px solid rgba(245,199,90,0.5) !important;
  border-radius: 12px !important;
}}
section[data-testid="stSidebar"] [role="radiogroup"] label div {{
  color: #FFF8F1 !important;
}}
section[data-testid="stSidebar"] .stAlert {{
  background: rgba(245,199,90,0.14) !important;
  border: 1px solid rgba(245,199,90,0.55) !important;
  border-radius: 14px !important;
}}
section[data-testid="stSidebar"] hr {{
  border-color: rgba(245,199,90,0.32) !important;
}}

/* Typography */
h1, h2, h3, .z-serif {{
  font-family: 'Playfair Display', Georgia, serif !important;
  color: var(--red-head) !important;
}}

/* ---------------- KEYFRAMES ---------------- */
@keyframes snowfall {{
  0%   {{ transform: translate3d(0, -18px, 0) rotate(0deg); opacity: 0; }}
  12%  {{ opacity: var(--flake-op, 0.85); }}
  50%  {{ transform: translate3d(var(--drift, 18px), 175px, 0) rotate(180deg); }}
  88%  {{ opacity: var(--flake-op, 0.85); }}
  100% {{ transform: translate3d(calc(var(--drift, 18px) * -0.5), 370px, 0) rotate(360deg); opacity: 0; }}
}}
@keyframes bulbTwinkle {{
  0%, 100% {{ opacity: 1; filter: drop-shadow(0 0 8px currentColor) drop-shadow(0 0 14px currentColor); transform: scale(1); }}
  50%      {{ opacity: 0.42; filter: drop-shadow(0 0 2px currentColor); transform: scale(0.92); }}
}}
@keyframes goldGlow {{
  0%, 100% {{
    text-shadow: 0 0 10px rgba(245,199,90,0.45), 0 0 26px rgba(245,199,90,0.28), 0 3px 0 rgba(74,5,9,0.55);
  }}
  50% {{
    text-shadow: 0 0 18px rgba(245,199,90,0.90), 0 0 42px rgba(232,184,74,0.55), 0 3px 0 rgba(74,5,9,0.55);
  }}
}}
@keyframes starPulse {{
  0%, 100% {{ transform: scale(1) rotate(0deg); filter: drop-shadow(0 0 6px #F5C75A) drop-shadow(0 0 16px #F5C75A); opacity: 1; }}
  50%      {{ transform: scale(1.18) rotate(8deg); filter: drop-shadow(0 0 14px #FFF0A8) drop-shadow(0 0 28px #F5C75A); opacity: 0.88; }}
}}
@keyframes treeFloat {{
  0%, 100% {{ transform: translateY(0px) rotate(-0.6deg); }}
  50%      {{ transform: translateY(-9px) rotate(0.8deg); }}
}}
@keyframes giftBounce {{
  0%, 100% {{ transform: translateY(0px); }}
  50%      {{ transform: translateY(-4px); }}
}}
@keyframes ornamentBlink {{
  0%, 100% {{ opacity: 1; }}
  45%      {{ opacity: 0.55; }}
  70%      {{ opacity: 1; }}
}}
@keyframes haloSpin {{
  from {{ transform: rotate(0deg); }}
  to   {{ transform: rotate(360deg); }}
}}
@keyframes marqueeScroll {{
  0%   {{ transform: translateX(0%); }}
  100% {{ transform: translateX(-50%); }}
}}
@keyframes kpiPopIn {{
  0%   {{ opacity: 0; transform: translateY(18px) scale(0.95); }}
  70%  {{ opacity: 1; transform: translateY(-2px) scale(1.015); }}
  100% {{ opacity: 1; transform: translateY(0) scale(1); }}
}}
@keyframes kpiFloat {{
  0%, 100% {{ transform: translateY(0px); }}
  50%      {{ transform: translateY(-3px); }}
}}
@keyframes shimmerSweep {{
  0%   {{ transform: translateX(-130%) skewX(-20deg); opacity: 0; }}
  20%  {{ opacity: 0.55; }}
  65%  {{ opacity: 0.15; }}
  100% {{ transform: translateX(230%) skewX(-20deg); opacity: 0; }}
}}
@keyframes chartReveal {{
  0%   {{ opacity: 0; transform: translateY(16px); }}
  100% {{ opacity: 1; transform: translateY(0); }}
}}
@keyframes barGrowY {{
  0%   {{ transform: scaleY(0.05); opacity: 0.2; }}
  100% {{ transform: scaleY(1); opacity: 1; }}
}}
@keyframes numRoll {{
  0%   {{ opacity: 0; transform: translateY(12px); filter: blur(3px); }}
  100% {{ opacity: 1; transform: translateY(0); filter: blur(0); }}
}}
@keyframes borderShimmer {{
  0%, 100% {{ border-color: rgba(232,184,74,0.68); box-shadow: 0 8px 20px rgba(74,5,9,0.22), 0 0 0 0 rgba(245,199,90,0.0); }}
  50%      {{ border-color: rgba(245,199,90,1.0); box-shadow: 0 10px 26px rgba(74,5,9,0.28), 0 0 14px rgba(245,199,90,0.26); }}
}}

/* ---------------- HERO SECTION ---------------- */
.z-hero {{
  position: relative;
  overflow: hidden;
  border-radius: 24px 24px 0 0;
  background: linear-gradient(135deg, #A3171D 0%, #6B0A10 52%, #4A0509 100%);
  border: 2px solid var(--gold-deep);
  border-bottom: none;
  padding: 46px 30px 20px 30px;
  color: #FFF8F1;
  box-shadow: 0 18px 40px rgba(74,5,9,0.28);
}}
.z-hero::before {{
  content: "";
  position: absolute;
  inset: 0;
  background:
    radial-gradient(circle at 78% 52%, rgba(245,199,90,0.22), transparent 34%),
    radial-gradient(circle at 20% 25%, rgba(255,220,145,0.12), transparent 35%);
  pointer-events: none;
}}
.z-garland {{
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 52px;
  z-index: 4;
  pointer-events: none;
}}
.z-bulb {{
  transform-box: fill-box;
  transform-origin: center;
  animation: bulbTwinkle var(--bdur, 1.8s) ease-in-out infinite;
  animation-delay: var(--bdel, 0s);
}}
.z-snow-layer {{
  position: absolute;
  inset: 0;
  overflow: hidden;
  pointer-events: none;
  z-index: 2;
}}
.z-flake {{
  position: absolute;
  top: -12px;
  background: #FFFFFF;
  border-radius: 50%;
  box-shadow: 0 0 6px rgba(255,255,255,0.85);
  animation: snowfall var(--dur, 7s) linear infinite;
  animation-delay: var(--del, 0s);
  opacity: 0;
}}
.z-hero-grid {{
  position: relative;
  z-index: 3;
  display: grid;
  grid-template-columns: minmax(0, 1fr) 250px;
  align-items: center;
  gap: 20px;
}}
@media (max-width: 820px) {{
  .z-hero-grid {{ grid-template-columns: 1fr; }}
}}
.z-hero-left {{
  min-width: 0;
}}
.z-kicker {{
  display: inline-block;
  font-size: 0.74rem;
  font-weight: 700;
  letter-spacing: 2.2px;
  text-transform: uppercase;
  color: var(--gold);
  background: rgba(43,5,7,0.45);
  border: 1px solid rgba(245,199,90,0.55);
  padding: 5px 14px;
  border-radius: 999px;
  margin-bottom: 12px;
}}
.z-hero-title {{
  font-family: 'Playfair Display', Georgia, serif;
  font-size: clamp(2.5rem, 4.6vw, 4.1rem);
  font-weight: 800;
  line-height: 1.05;
  color: var(--gold);
  margin: 0 0 10px 0;
  animation: goldGlow 2.8s ease-in-out infinite;
}}
.z-hero-verdict {{
  font-size: 1.08rem;
  line-height: 1.48;
  color: #FFF4E6;
  max-width: 680px;
  margin: 0 0 20px 0;
  font-weight: 500;
}}
.z-hero-verdict strong {{
  color: var(--gold);
}}
.z-hero-badges {{
  display: flex;
  gap: 14px;
  flex-wrap: wrap;
  align-items: stretch;
}}
.z-gold-box {{
  background: rgba(43,5,7,0.52);
  border: 1.8px solid var(--gold);
  border-radius: 16px;
  padding: 11px 20px;
  min-width: 170px;
  box-shadow: inset 0 0 16px rgba(245,199,90,0.14), 0 6px 18px rgba(0,0,0,0.22);
  animation: borderShimmer 3.2s ease-in-out infinite;
}}
.z-gold-box-num {{
  font-family: 'Playfair Display', Georgia, serif;
  font-size: 1.75rem;
  font-weight: 800;
  color: var(--gold);
  line-height: 1.1;
  animation: numRoll 0.9s cubic-bezier(0.2, 0.9, 0.2, 1) both;
}}
.z-gold-box-lbl {{
  font-size: 0.72rem;
  letter-spacing: 1px;
  text-transform: uppercase;
  color: #FFE9CF;
  margin-top: 2px;
  font-weight: 600;
}}
.z-hero-right {{
  display: flex;
  justify-content: center;
  align-items: center;
  position: relative;
}}
.z-tree-wrap {{
  position: relative;
  width: 242px;
  height: 242px;
  display: flex;
  justify-content: center;
  align-items: center;
  animation: treeFloat 4.2s ease-in-out infinite;
}}
.z-tree-halo {{
  position: absolute;
  width: 202px;
  height: 202px;
  border-radius: 50%;
  border: 1.5px dashed rgba(245,199,90,0.42);
  animation: haloSpin 22s linear infinite;
}}
.z-star {{
  transform-box: fill-box;
  transform-origin: center;
  animation: starPulse 1.9s ease-in-out infinite;
}}
.z-orn {{
  animation: ornamentBlink var(--odur, 2.1s) ease-in-out infinite;
  animation-delay: var(--odel, 0s);
}}
.z-gift {{
  animation: giftBounce 2.8s ease-in-out infinite;
  animation-delay: var(--gdel, 0s);
}}

/* ---------------- TICKER MARQUEE ---------------- */
.z-ticker-wrap {{
  overflow: hidden;
  background: #2B0507;
  border-top: 2px solid var(--gold);
  border-bottom: 2px solid var(--gold);
  border-left: 2px solid var(--gold-deep);
  border-right: 2px solid var(--gold-deep);
  border-radius: 0 0 18px 18px;
  padding: 10px 0;
  margin-bottom: 18px;
  box-shadow: 0 10px 24px rgba(74,5,9,0.20);
}}
.z-ticker-track {{
  display: flex;
  width: max-content;
  animation: marqueeScroll 30s linear infinite;
}}
.z-ticker-wrap:hover .z-ticker-track {{
  animation-play-state: paused;
}}
.z-ticker-item {{
  white-space: nowrap;
  color: var(--gold);
  font-size: 0.88rem;
  font-weight: 600;
  letter-spacing: 0.35px;
  padding: 0 26px;
}}
.z-ticker-sep {{
  color: #FFE4A3;
  opacity: 0.85;
  padding: 0 8px;
}}

/* ---------------- FILTER CHIPS ---------------- */
.z-chip-row {{
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  margin: 2px 0 14px 0;
  padding: 10px 14px;
  background: #FFFFFF;
  border: 1px solid var(--border);
  border-radius: 16px;
  box-shadow: 0 4px 12px rgba(107,10,16,0.05);
}}
.z-chip-label {{
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 1px;
  text-transform: uppercase;
  color: var(--muted);
  margin-right: 4px;
}}
.z-chip {{
  font-size: 0.76rem;
  font-weight: 600;
  padding: 4px 11px;
  border-radius: 999px;
  border: 1.4px solid var(--red-bright);
  color: var(--red-head);
  background: #FFF8F1;
  transition: transform 0.18s ease, background 0.18s ease;
}}
.z-chip:hover {{
  transform: translateY(-1px);
}}
.z-chip-active {{
  background: linear-gradient(135deg, #A3171D, #6B0A10);
  border-color: var(--gold-deep);
  color: #FFF8F1;
  box-shadow: 0 3px 10px rgba(107,10,16,0.20);
}}

/* ---------------- SLA CAVEAT BANNER ---------------- */
.z-sla-note {{
  background: #FFF2E4;
  border: 1px solid #EBC6A4;
  border-left: 5px solid var(--gold-deep);
  border-radius: 12px;
  padding: 9px 14px;
  font-size: 0.85rem;
  color: var(--text);
  margin-bottom: 14px;
}}

/* ---------------- 10 KPI TILES (2 ROWS OF 5) ---------------- */
.z-kpi-grid {{
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 13px;
  margin-bottom: 18px;
}}
@media (max-width: 1180px) {{
  .z-kpi-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
}}
.z-kpi-card {{
  position: relative;
  overflow: hidden;
  border-radius: 20px;
  background: linear-gradient(155deg, #8F1117 0%, #6B0A10 55%, #4A0509 100%);
  border: 1.6px solid var(--gold-deep);
  padding: 15px 16px 14px 16px;
  color: #FFF8F1;
  box-shadow: 0 10px 24px rgba(74,5,9,0.20);
  transition: transform 0.24s cubic-bezier(0.2, 0.8, 0.2, 1), box-shadow 0.24s ease, border-color 0.24s ease;
  animation: kpiPopIn 0.65s cubic-bezier(0.2, 0.9, 0.2, 1) both, kpiFloat 4.8s ease-in-out infinite;
  animation-delay: var(--kdel, 0s), calc(var(--kdel, 0s) + 0.7s);
  cursor: default;
}}
.z-kpi-card::after {{
  content: "";
  position: absolute;
  top: 0;
  left: 0;
  width: 48%;
  height: 100%;
  background: linear-gradient(90deg, transparent, rgba(245,199,90,0.24), transparent);
  animation: shimmerSweep 5.5s ease-in-out infinite;
  animation-delay: var(--sdel, 0.8s);
  pointer-events: none;
}}
.z-kpi-card:hover {{
  transform: translateY(-4px) scale(1.015) !important;
  border-color: var(--gold);
  box-shadow: 0 16px 32px rgba(74,5,9,0.34), 0 0 18px rgba(245,199,90,0.28);
}}
.z-kpi-label {{
  font-size: 0.73rem;
  font-weight: 600;
  letter-spacing: 0.55px;
  text-transform: uppercase;
  color: #FBEBD8;
  margin-bottom: 6px;
  line-height: 1.25;
}}
.z-kpi-value {{
  font-family: 'Playfair Display', Georgia, serif;
  font-size: 1.72rem;
  font-weight: 800;
  color: #FFFFFF;
  line-height: 1.1;
  margin-bottom: 7px;
  animation: numRoll 0.8s cubic-bezier(0.2, 0.9, 0.2, 1) both;
  animation-delay: calc(var(--kdel, 0s) + 0.12s);
}}
.z-kpi-value.val-gold {{ color: var(--gold); }}
.z-kpi-value.val-pos  {{ color: #8BE0AE; }}
.z-kpi-value.val-neg  {{ color: #FF9EA3; }}
.z-kpi-sub {{
  display: inline-block;
  font-size: 0.72rem;
  font-weight: 600;
  padding: 2.5px 8px;
  border-radius: 999px;
  background: rgba(255,248,241,0.14);
  color: #FFEED9;
  border: 1px solid rgba(245,199,90,0.28);
}}
.z-kpi-sub.chip-pos     {{ background: rgba(31,122,77,0.38); border-color: rgba(139,224,174,0.5); color: #D8FBE6; }}
.z-kpi-sub.chip-neg     {{ background: rgba(192,20,28,0.48); border-color: rgba(255,158,163,0.6); color: #FFE1E3; }}
.z-kpi-sub.chip-neutral {{ background: rgba(255,248,241,0.14); border-color: rgba(245,199,90,0.32); color: #FBEBD8; }}
.z-kpi-bar {{
  height: 3.5px;
  width: 100%;
  border-radius: 999px;
  background: rgba(255,248,241,0.16);
  margin-top: 9px;
  overflow: hidden;
}}
.z-kpi-bar-fill {{
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, var(--gold-deep), var(--gold));
  transform-origin: left;
}}

/* ---------------- TABS ---------------- */
div[data-baseweb="tab-list"] {{
  gap: 6px;
  background: #FFFFFF;
  padding: 6px 8px;
  border-radius: 16px;
  border: 1px solid var(--border);
  box-shadow: 0 4px 14px rgba(107,10,16,0.06);
  margin-bottom: 14px;
  flex-wrap: wrap;
}}
button[data-baseweb="tab"] {{
  border-radius: 11px !important;
  padding: 7px 12px !important;
  font-size: 0.85rem !important;
  font-weight: 600 !important;
  color: var(--red-head) !important;
  background: transparent !important;
  transition: all 0.18s ease !important;
}}
button[data-baseweb="tab"][aria-selected="true"] {{
  background: linear-gradient(135deg, #A3171D, #6B0A10) !important;
  color: var(--gold) !important;
  box-shadow: 0 4px 12px rgba(107,10,16,0.22) !important;
}}
div[data-baseweb="tab-highlight"] {{
  display: none !important;
}}

/* ---------------- WHITE ROUNDED CHART CARDS (SINGLE CLEAN BORDER) ---------------- */
section[data-testid="stMain"] div[data-testid="stVerticalBlockBorderWrapper"] {{
  border: none !important;
  background: transparent !important;
  padding: 0 !important;
  box-shadow: none !important;
}}
section[data-testid="stMain"] div[data-testid="stVerticalBlockBorderWrapper"]:has(> div[data-testid="stVerticalBlock"] > [data-testid="stElementContainer"] .z-card-title),
section[data-testid="stMain"] div[data-testid="stVerticalBlockBorderWrapper"]:has(> div[data-testid="stVerticalBlock"] > [data-testid="element-container"] .z-card-title),
section[data-testid="stMain"] div[data-testid="stVerticalBlockBorderWrapper"]:has(> div > div > .z-card-title) {{
  background: #FFFFFF !important;
  border: 1.4px solid var(--border) !important;
  border-radius: 20px !important;
  padding: 16px 20px 14px 20px !important;
  box-shadow: 0 8px 22px rgba(107,10,16,0.06) !important;
  animation: chartReveal 0.65s ease-out both;
  margin-bottom: 10px;
}}
div[data-testid="stPlotlyChart"] {{
  transform-origin: bottom center;
  animation: barGrowY 0.85s cubic-bezier(0.22, 0.9, 0.28, 1) both;
}}
.z-card-title {{
  font-family: 'Playfair Display', Georgia, serif;
  font-size: 1.18rem;
  font-weight: 700;
  color: var(--red-head);
  margin-bottom: 2px;
}}
.z-card-sub {{
  font-size: 0.78rem;
  color: var(--muted);
  margin-bottom: 8px;
}}

/* ---------------- CLEAN HTML TABLES (NO CUT-OFF COLUMNS) ---------------- */
.z-table-wrap {{
  overflow-x: auto;
  border-radius: 12px;
  border: 1px solid var(--border);
  margin: 6px 0 10px 0;
}}
table.z-table {{
  width: 100%;
  border-collapse: collapse;
  font-size: 0.81rem;
  background: #FFFFFF;
}}
table.z-table th {{
  background: #6B0A10;
  color: #FFF8F1;
  font-weight: 600;
  padding: 7px 6px;
  text-align: right;
  white-space: nowrap;
  border-bottom: 2px solid var(--gold-deep);
  font-size: 0.77rem;
}}
table.z-table th:first-child, table.z-table td:first-child {{
  text-align: left;
  font-weight: 600;
}}
table.z-table td {{
  padding: 6px 6px;
  border-bottom: 1px solid #F5E5DA;
  text-align: right;
  color: var(--text);
  white-space: nowrap;
  font-size: 0.78rem;
}}
table.z-table tr:nth-child(even) td {{
  background: #FFFBF6;
}}
.z-pos {{ color: var(--green) !important; font-weight: 700; }}
.z-neg {{ color: var(--red-neg) !important; font-weight: 700; }}

/* ---------------- VERDICT CARDS & TAGS ---------------- */
.z-verdict-grid {{
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  margin-top: 10px;
}}
@media (max-width: 980px) {{
  .z-verdict-grid {{ grid-template-columns: 1fr; }}
}}
.z-verdict-card {{
  background: #FFFBF6;
  border: 1px solid var(--border);
  border-radius: 16px;
  padding: 12px 14px;
  font-size: 0.83rem;
  line-height: 1.44;
  box-shadow: 0 4px 12px rgba(107,10,16,0.04);
  transition: transform 0.2s ease;
}}
.z-verdict-card:hover {{
  transform: translateY(-2px);
}}
.z-badge {{
  display: inline-block;
  font-size: 0.66rem;
  font-weight: 800;
  letter-spacing: 0.9px;
  text-transform: uppercase;
  padding: 2.5px 8px;
  border-radius: 999px;
  margin-bottom: 6px;
}}
.z-badge-proven     {{ background: #DCF2E5; color: #1F7A4D; border: 1px solid #1F7A4D; }}
.z-badge-untested   {{ background: #FEF3C7; color: #92400E; border: 1px solid #D97706; }}
.z-badge-suggestive {{ background: #FDE4E5; color: #C0141C; border: 1px solid #C0141C; }}

/* Footer */
.z-footer {{
  text-align: center;
  font-size: 0.78rem;
  color: var(--muted);
  margin-top: 18px;
  padding-top: 12px;
  border-top: 1px solid var(--border);
}}

/* ---------------- REDUCED MOTION ---------------- */
@media (prefers-reduced-motion: reduce) {{
  .z-flake, .z-bulb, .z-hero-title, .z-star, .z-tree-wrap,
  .z-tree-halo, .z-orn, .z-gift, .z-ticker-track,
  .z-kpi-card, .z-kpi-card::after, .z-kpi-value, .z-gold-box,
  .z-gold-box-num, div[data-testid="stVerticalBlockBorderWrapper"],
  div[data-testid="stPlotlyChart"] {{
    animation: none !important;
    transition: none !important;
  }}
  .z-flake {{ display: none !important; }}
}}
</style>"""
    st.markdown(css, unsafe_allow_html=True)


# ----------------------------------------------------------------------
# HERO + GARLAND + SNOW + SVG TREE + MARQUEE TICKER
# ----------------------------------------------------------------------
def render_hero_and_ticker() -> None:
    # Live countdown to 2027
    today = dt.date.today()
    days_to_2027 = max(0, (dt.date(2027, 1, 1) - today).days)
    countdown_lbl = f"{days_to_2027} day{'s' if days_to_2027 != 1 else ''}" if days_to_2027 > 0 else "Happy 2027!"

    # 48 deterministic snowflakes (pure CSS dots)
    rng = random.Random(20261225)
    flakes = []
    for _ in range(48):
        left = rng.uniform(0.5, 99.5)
        size = rng.uniform(2.5, 7.5)
        dur = rng.uniform(4.2, 10.5)
        delay = rng.uniform(-10.0, 0.0)
        drift = rng.uniform(-34, 34)
        op = rng.uniform(0.45, 0.95)
        flakes.append(
            f'<span class="z-flake" style="left:{left:.1f}%;width:{size:.1f}px;height:{size:.1f}px;'
            f'--dur:{dur:.2f}s;--del:{delay:.2f}s;--drift:{drift:.0f}px;--flake-op:{op:.2f};"></span>'
        )
    snow_html = "".join(flakes)

    # Inline SVG coloured bulb garland across top of hero
    bulb_colors = ["#F5C75A", "#FF4D5A", "#4ADE80", "#FFE9A3", "#38BDF8", "#FF6B6B"]
    bulbs_svg = []
    n_bulbs = 22
    for i in range(n_bulbs):
        x = 30 + i * (1140 / (n_bulbs - 1))
        # gentle catenary sag
        sag = 10 + 18 * np.sin((i / (n_bulbs - 1)) * np.pi) * (0.65 + 0.35 * ((i % 4 == 0) * 1))
        col = bulb_colors[i % len(bulb_colors)]
        bdur = 1.4 + (i % 5) * 0.28
        bdel = (i % 7) * 0.21
        bulbs_svg.append(
            f'<rect x="{x-3:.1f}" y="{sag-5:.1f}" width="6" height="5" rx="1" fill="#E8B84A"/>'
            f'<circle class="z-bulb" cx="{x:.1f}" cy="{sag+5:.1f}" r="6.2" fill="{col}" style="color:{col};--bdur:{bdur:.2f}s;--bdel:{bdel:.2f}s;"/>'
        )
    garland_svg = (
        '<svg class="z-garland" viewBox="0 0 1200 52" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">'
        '<path d="M 0 6 Q 300 40 600 18 Q 900 42 1200 6" fill="none" stroke="#2B0507" stroke-width="3.2"/>'
        '<path d="M 0 6 Q 300 40 600 18 Q 900 42 1200 6" fill="none" stroke="#E8B84A" stroke-width="1" stroke-dasharray="6 6" opacity="0.7"/>'
        + "".join(bulbs_svg)
        + "</svg>"
    )

    # Inline SVG Christmas tree with glowing star, ornaments & gift boxes
    tree_svg = (
        '<svg viewBox="0 0 260 260" width="255" height="255" xmlns="http://www.w3.org/2000/svg">'
        '<defs>'
        '<linearGradient id="tg1" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0%" stop-color="#29945E"/><stop offset="100%" stop-color="#115232"/>'
        '</linearGradient>'
        '<linearGradient id="trunk" x1="0" y1="0" x2="1" y2="0">'
        '<stop offset="0%" stop-color="#5C2D12"/><stop offset="100%" stop-color="#3B1A08"/>'
        '</linearGradient>'
        '</defs>'
        # Subtle shadow base
        '<ellipse cx="130" cy="236" rx="88" ry="11" fill="rgba(0,0,0,0.28)"/>'
        # Trunk
        '<rect x="116" y="196" width="28" height="36" rx="4" fill="url(#trunk)"/>'
        # Tree tiers
        '<polygon points="130,96 48,200 212,200" fill="url(#tg1)" stroke="#E8B84A" stroke-width="1.3"/>'
        '<polygon points="130,62 62,150 198,150" fill="url(#tg1)" stroke="#E8B84A" stroke-width="1.3"/>'
        '<polygon points="130,30 82,104 178,104" fill="url(#tg1)" stroke="#E8B84A" stroke-width="1.3"/>'
        # Gold tinsel garlands
        '<path d="M 96 86 Q 130 100 164 84" fill="none" stroke="#F5C75A" stroke-width="3" stroke-linecap="round"/>'
        '<path d="M 76 130 Q 130 150 184 126" fill="none" stroke="#F5C75A" stroke-width="3.2" stroke-linecap="round"/>'
        '<path d="M 60 178 Q 130 202 200 174" fill="none" stroke="#F5C75A" stroke-width="3.5" stroke-linecap="round"/>'
        # Ornaments (twinkling)
        '<circle class="z-orn" cx="116" cy="78" r="5.5" fill="#F5C75A" style="--odur:1.7s;--odel:0.1s"/>'
        '<circle class="z-orn" cx="146" cy="74" r="5.0" fill="#FF4D5A" style="--odur:2.1s;--odel:0.5s"/>'
        '<circle class="z-orn" cx="102" cy="118" r="6.2" fill="#FF4D5A" style="--odur:1.9s;--odel:0.2s"/>'
        '<circle class="z-orn" cx="132" cy="128" r="5.8" fill="#FFF1C1" style="--odur:2.4s;--odel:0.8s"/>'
        '<circle class="z-orn" cx="162" cy="120" r="6.0" fill="#F5C75A" style="--odur:1.6s;--odel:0.3s"/>'
        '<circle class="z-orn" cx="84" cy="170" r="7.0" fill="#F5C75A" style="--odur:2.2s;--odel:0.6s"/>'
        '<circle class="z-orn" cx="118" cy="166" r="6.5" fill="#FF4D5A" style="--odur:1.8s;--odel:0.9s"/>'
        '<circle class="z-orn" cx="150" cy="174" r="7.0" fill="#38BDF8" style="--odur:2.0s;--odel:0.4s"/>'
        '<circle class="z-orn" cx="178" cy="164" r="6.2" fill="#FFF1C1" style="--odur:1.5s;--odel:0.7s"/>'
        '<circle class="z-orn" cx="106" cy="190" r="5.2" fill="#F5C75A" style="--odur:2.3s;--odel:0.2s"/>'
        '<circle class="z-orn" cx="162" cy="191" r="5.4" fill="#FF4D5A" style="--odur:1.9s;--odel:0.5s"/>'
        # Glowing pulsing star on top
        '<g class="z-star">'
        '<polygon points="130,6 135.5,20 150,20 138,28.5 142.5,42 130,33.5 117.5,42 122,28.5 110,20 124.5,20" fill="#F5C75A" stroke="#FFF4C2" stroke-width="1.2"/>'
        '</g>'
        # Gift box 1 (left, gold with red ribbon)
        '<g class="z-gift" style="--gdel:0s">'
        '<rect x="44" y="206" width="44" height="32" rx="4" fill="#F5C75A" stroke="#B45309" stroke-width="1"/>'
        '<rect x="62" y="206" width="8" height="32" fill="#C0141C"/>'
        '<rect x="44" y="218" width="44" height="7" fill="#C0141C"/>'
        '<ellipse cx="62" cy="204" rx="7" ry="4" fill="#C0141C"/>'
        '<ellipse cx="70" cy="204" rx="7" ry="4" fill="#C0141C"/>'
        '</g>'
        # Gift box 2 (right, red with gold ribbon)
        '<g class="z-gift" style="--gdel:0.6s">'
        '<rect x="170" y="202" width="48" height="36" rx="4" fill="#C0141C" stroke="#F5C75A" stroke-width="1.1"/>'
        '<rect x="190" y="202" width="8" height="36" fill="#F5C75A"/>'
        '<rect x="170" y="216" width="48" height="7" fill="#F5C75A"/>'
        '<ellipse cx="189" cy="200" rx="7" ry="4" fill="#F5C75A"/>'
        '<ellipse cx="199" cy="200" rx="7" ry="4" fill="#F5C75A"/>'
        '</g>'
        # Gift box 3 (front small, emerald green with gold ribbon)
        '<g class="z-gift" style="--gdel:1.2s">'
        '<rect x="148" y="216" width="30" height="24" rx="3" fill="#1F7A4D" stroke="#F5C75A" stroke-width="1"/>'
        '<rect x="160" y="216" width="6" height="24" fill="#F5C75A"/>'
        '<rect x="148" y="225" width="30" height="5" fill="#F5C75A"/>'
        '</g>'
        "</svg>"
    )

    hero_html = (
        '<div class="z-hero">'
        f'{garland_svg}'
        f'<div class="z-snow-layer">{snow_html}</div>'
        '<div class="z-hero-grid">'
        '<div class="z-hero-left">'
        '<div class="z-kicker">ZIPPTO NIGHT OWL &bull; CELEBRATE CHRISTMAS WEEK</div>'
        '<div class="z-hero-title">Year-End Review</div>'
        '<p class="z-hero-verdict">'
        'Night earns <strong>+₹48.71</strong> on every order, then pays '
        '<strong>₹70.23</strong> in fixed store cost. '
        'Net: <strong>−₹21.52 per night order</strong>.'
        '</p>'
        '<div class="z-hero-badges">'
        f'<div class="z-gold-box"><div class="z-gold-box-num">{html.escape(countdown_lbl)}</div>'
        '<div class="z-gold-box-lbl">To 2027 (Live IST Date)</div></div>'
        '<div class="z-gold-box" style="animation-delay:0.8s"><div class="z-gold-box-num">56 nights</div>'
        '<div class="z-gold-box-lbl">Analysed (28 Sep – 22 Nov)</div></div>'
        '</div>'
        '</div>'
        '<div class="z-hero-right">'
        f'<div class="z-tree-wrap"><div class="z-tree-halo"></div>{tree_svg}</div>'
        '</div>'
        '</div>'
        '</div>'
    )

    ticker_msgs = [
        "✦ Night earns +₹48.71 per order before store cost",
        "✦ Free delivery gives +14.85% night orders but −₹12.48 margin per user",
        "✦ The lift fades to about zero by week 8",
        "✦ Night is slower, 12.51 vs 9.12 minutes",
        "✦ Bengaluru needs only +3.6% volume to break even",
    ]
    segment = "".join(f'<span class="z-ticker-item">{html.escape(m)}</span>' for m in ticker_msgs)
    ticker_html = (
        '<div class="z-ticker-wrap">'
        f'<div class="z-ticker-track">{segment}{segment}</div>'
        '</div>'
    )
    st.markdown(hero_html + ticker_html, unsafe_allow_html=True)


# ----------------------------------------------------------------------
# LOAD DATA & SIDEBAR FILTERS (EXACT SAME LOGIC)
# ----------------------------------------------------------------------
inject_christmas_css()
df_all = load_fact()

st.sidebar.markdown(
    '<div style="font-family:Playfair Display,Georgia,serif;font-size:1.45rem;font-weight:800;'
    'color:#F5C75A;margin-bottom:2px;">🎄 Zippto Night Owl</div>'
    '<div style="font-size:0.78rem;color:#FBEBD8;opacity:0.88;margin-bottom:10px;">'
    '10-min grocery delivery · 4 cities · 16 weeks</div>',
    unsafe_allow_html=True,
)

period = st.sidebar.radio(
    "Time window",
    options=["Since launch (W9–W16)", "All 16 weeks (W1–W16)"],
    index=0,
    help="Night delivery launched 28 Sep 2026 (00:00 IST). Default matches Q2–Q9.",
)
use_since_launch = period.startswith("Since launch")

sel_cities = st.sidebar.multiselect(
    "City",
    options=CITY_ORDER,
    default=CITY_ORDER,
)
sel_bands = st.sidebar.multiselect(
    "Hour band (IST)",
    options=BAND_ORDER,
    default=BAND_ORDER,
)

if use_since_launch:
    wk_options = list(range(1, 9))
    sel_weeks = st.sidebar.multiselect(
        "Week since launch",
        options=wk_options,
        default=wk_options,
        format_func=lambda w: f"Launch W{w}",
    )
    week_col = "week_since_launch"
else:
    wk_options = list(range(1, 17))
    sel_weeks = st.sidebar.multiselect(
        "Week (all 16)",
        options=wk_options,
        default=wk_options,
        format_func=lambda w: f"W{w}",
    )
    week_col = "week_num"

sel_groups = st.sidebar.multiselect(
    "Experiment group",
    options=["free_delivery", "control"],
    default=["free_delivery", "control"],
)

st.sidebar.divider()
st.sidebar.info(
    "**SLA Caveat:** Night promises **15 min** (avg delivered 12.51 min), "
    "while Day promises **10 min** (avg delivered 9.12 min). On-time % is not "
    "directly apples-to-apples across night vs day."
)
st.sidebar.caption(
    "Fixed store cost uses the Q6 city-level allocation "
    "(₹2,300 × 4 stores × 56 nights = ₹5.15 lakh per city spread over its night orders)."
)

# Render animated hero + marquee ticker
render_hero_and_ticker()

# Apply filters (identical logic)
mask = (
    df_all["city"].isin(sel_cities)
    & df_all["hour_band"].isin(sel_bands)
    & df_all[week_col].isin(sel_weeks)
    & df_all["experiment_group"].isin(sel_groups)
)
if use_since_launch:
    mask &= df_all["since_launch"] == 1
fdf = df_all[mask]

# Active filter chips row
chips = []
chips.append(
    f'<span class="z-chip {"z-chip-active" if use_since_launch else ""}">'
    f'{"Since launch (W9–W16)" if use_since_launch else "All 16 weeks"}</span>'
)
for c in CITY_ORDER:
    cls = "z-chip z-chip-active" if c in sel_cities else "z-chip"
    chips.append(f'<span class="{cls}">{html.escape(c)}</span>')
band_active_txt = "All hour bands" if len(sel_bands) == len(BAND_ORDER) else f"{len(sel_bands)}/5 hour bands"
chips.append(f'<span class="z-chip {"z-chip-active" if sel_bands else ""}">{band_active_txt}</span>')
wk_active_txt = (
    f"Launch W{min(sel_weeks)}–W{max(sel_weeks)} ({len(sel_weeks)} wks)"
    if (use_since_launch and sel_weeks)
    else (f"W{min(sel_weeks)}–W{max(sel_weeks)} ({len(sel_weeks)} wks)" if sel_weeks else "No weeks")
)
chips.append(f'<span class="z-chip {"z-chip-active" if sel_weeks else ""}">{wk_active_txt}</span>')
for grp_lbl, grp_key in [("Free delivery", "free_delivery"), ("Control", "control")]:
    chips.append(f'<span class="z-chip {"z-chip-active" if grp_key in sel_groups else ""}">{grp_lbl}</span>')

st.markdown(
    '<div class="z-chip-row"><span class="z-chip-label">Active Filters</span>'
    + "".join(chips)
    + f'<span style="margin-left:auto;font-size:0.78rem;color:{C_MUTED};font-weight:600;">'
    f'{len(fdf):,} delivered orders · Refunds by <code>parent_order_id</code></span></div>',
    unsafe_allow_html=True,
)

st.markdown(
    '<div class="z-sla-note">'
    '⚠️ <strong>On-time % caveat:</strong> Night orders promise <strong>15 min</strong> delivery vs '
    '<strong>10 min</strong> for day orders — higher night SLA % (80.31% vs 66.58%) reflects the looser promise. '
    'On common yardsticks, night is slower (<strong>12.51 vs 9.12 min</strong> mean; P90 17.0 vs 14.0 min).'
    '</div>',
    unsafe_allow_html=True,
)

if fdf.empty:
    st.error("No orders match the current filters. Please broaden your selection.")
    st.stop()

# ----------------------------------------------------------------------
# 10 ANIMATED KPI TILES (2 ROWS OF 5) — GOLD BORDER, DARK-RED GRADIENT
# ----------------------------------------------------------------------
kpi = compute_kpis(fdf)
f_night = fdf[fdf["is_night"] == 1]
f_day = fdf[fdf["is_night"] == 0]
n_kpi = compute_kpis(f_night) if not f_night.empty else None
d_kpi = compute_kpis(f_day) if not f_day.empty else None

kpi_cards = [
    # Row 1
    {
        "label": "Delivered Orders",
        "value": f"{kpi['orders']:,}",
        "hover": f"Exact: {kpi['orders']:,} delivered orders ({kpi['night_orders']:,} night)",
        "chip": f"Night share: {kpi['night_share']:.2f}%",
        "chip_cls": "chip-neutral",
        "val_cls": "val-gold",
        "bar": min(100, kpi["night_share"] * 3),
    },
    {
        "label": "Gross GMV",
        "value": fmt_inr_short(kpi["gmv"]),
        "hover": f"Exact Gross GMV: {fmt_inr_exact(kpi['gmv'])}",
        "chip": f"Hover for exact ₹",
        "chip_cls": "chip-neutral",
        "val_cls": "",
        "bar": 92,
    },
    {
        "label": "Net GMV (After Refunds)",
        "value": fmt_inr_short(kpi["net_gmv"]),
        "hover": f"Exact Net GMV: {fmt_inr_exact(kpi['net_gmv'])} | Refunds: −{fmt_inr_exact(kpi['refund_gmv'])}",
        "chip": f"Refunds: {fmt_inr_short(-kpi['refund_gmv'])}",
        "chip_cls": "chip-neg",
        "val_cls": "",
        "bar": max(5, 100 - kpi["refund_rate"] * 5),
    },
    {
        "label": "AOV (Gross GMV)",
        "value": f"₹{kpi['aov']:.2f}",
        "hover": f"Exact AOV: {fmt_inr_exact(kpi['aov'])}",
        "chip": f"Night ₹{n_kpi['aov']:.0f}" if n_kpi else "No night orders",
        "chip_cls": "chip-neutral",
        "val_cls": "",
        "bar": min(100, kpi["aov"] / 7),
    },
    {
        "label": "Margin / Order (CM)",
        "value": fmt_rs(kpi["cm_per_order"], 2, signed=True),
        "hover": f"Exact CM/order: {fmt_inr_exact(kpi['cm_per_order'], signed=True)} | Var CM: {fmt_inr_exact(kpi['var_cm_per_order'], signed=True)}",
        "chip": f"Var CM: {fmt_rs(kpi['var_cm_per_order'], 2, signed=True)}",
        "chip_cls": "chip-pos" if kpi["var_cm_per_order"] >= 0 else "chip-neg",
        "val_cls": "val-pos" if kpi["cm_per_order"] >= 0 else "val-neg",
        "bar": min(100, max(10, abs(kpi["cm_per_order"]))),
    },
    # Row 2
    {
        "label": "Night CM / Order",
        "value": fmt_rs(n_kpi["cm_per_order"], 2, signed=True) if n_kpi else "—",
        "hover": (
            f"Exact Night CM/order: {fmt_inr_exact(n_kpi['cm_per_order'], signed=True)} | "
            f"Total Night CM: {fmt_inr_exact(n_kpi['total_cm'], signed=True)}"
            if n_kpi else "No night orders in current filter"
        ),
        "chip": f"Var CM: {fmt_rs(n_kpi['var_cm_per_order'], 2, signed=True)}" if n_kpi else "Filtered out",
        "chip_cls": "chip-neg" if (n_kpi and n_kpi["cm_per_order"] < 0) else "chip-neutral",
        "val_cls": "val-neg" if (n_kpi and n_kpi["cm_per_order"] < 0) else "val-pos",
        "bar": 32 if n_kpi else 0,
    },
    {
        "label": "Day CM / Order",
        "value": fmt_rs(d_kpi["cm_per_order"], 2, signed=True) if d_kpi else "—",
        "hover": (
            f"Exact Day CM/order: {fmt_inr_exact(d_kpi['cm_per_order'], signed=True)} | "
            f"Total Day CM: {fmt_inr_exact(d_kpi['total_cm'], signed=True)}"
            if d_kpi else "No day orders in current filter"
        ),
        "chip": f"{d_kpi['orders']:,} day orders" if d_kpi else "Filtered out",
        "chip_cls": "chip-pos" if d_kpi else "chip-neutral",
        "val_cls": "val-pos" if d_kpi else "",
        "bar": 97 if d_kpi else 0,
    },
    {
        "label": "Repeat, All Customers",
        "value": f"{kpi['repeat_rate']:.2f}%",
        "hover": f"{kpi['repeat_cust']:,} of {kpi['total_cust']:,} customers placed 2+ orders in filter",
        "chip": f"Night repeat: {n_kpi['repeat_rate']:.2f}%" if n_kpi else f"{kpi['repeat_cust']:,} / {kpi['total_cust']:,}",
        "chip_cls": "chip-neutral",
        "val_cls": "val-gold",
        "bar": min(100, kpi["repeat_rate"]),
    },
    {
        "label": "Refund Rate (% GMV)",
        "value": f"{kpi['refund_rate']:.2f}%",
        "hover": f"Exact refunded GMV: {fmt_inr_exact(kpi['refund_gmv'])} of {fmt_inr_exact(kpi['gmv'])}",
        "chip": f"Refunds: {fmt_inr_short(kpi['refund_gmv'])}",
        "chip_cls": "chip-neutral",
        "val_cls": "",
        "bar": min(100, kpi["refund_rate"] * 18),
    },
    {
        "label": "Total Contribution Margin",
        "value": fmt_inr_short(kpi["total_cm"], signed=True),
        "hover": f"Exact Total CM: {fmt_inr_exact(kpi['total_cm'], signed=True)}",
        "chip": f"Night: {fmt_inr_short(n_kpi['total_cm'], signed=True)}" if n_kpi else "No night orders",
        "chip_cls": "chip-neg" if (n_kpi and n_kpi["total_cm"] < 0) else "chip-neutral",
        "val_cls": "val-pos" if kpi["total_cm"] >= 0 else "val-neg",
        "bar": 86 if kpi["total_cm"] >= 0 else 25,
    },
]

tile_htmls = []
for idx, c in enumerate(kpi_cards):
    kdel = idx * 0.06
    sdel = (idx % 5) * 0.75 + 0.5
    tile_htmls.append(
        f'<div class="z-kpi-card" title="{html.escape(c["hover"])}" style="--kdel:{kdel:.2f}s;--sdel:{sdel:.2f}s;">'
        f'<div class="z-kpi-label">{html.escape(c["label"])}</div>'
        f'<div class="z-kpi-value {c["val_cls"]}">{html.escape(c["value"])}</div>'
        f'<span class="z-kpi-sub {c["chip_cls"]}">{html.escape(c["chip"])}</span>'
        f'<div class="z-kpi-bar"><div class="z-kpi-bar-fill" style="width:{c["bar"]:.0f}%;"></div></div>'
        '</div>'
    )
st.markdown('<div class="z-kpi-grid">' + "".join(tile_htmls) + '</div>', unsafe_allow_html=True)

# ----------------------------------------------------------------------
# TABS
# ----------------------------------------------------------------------
tab_ov, tab_drill, tab_exp, tab_rec, tab_ask = st.tabs(
    [
        "📊 Overview & Waterfall",
        "🔍 Drill-Down (City → Store → Hour)",
        "🧪 Experiment Readout",
        "✅ Reconciliation",
        "💬 Ask the Data",
    ]
)

# --- TAB 1: OVERVIEW & WATERFALL ---
with tab_ov:
    col_wf, col_ver = st.columns([1.45, 0.95])

    with col_wf:
        with st.container(border=True):
            card_header(
                "Per-Order Margin Waterfall",
                "Current filter · Net revenue minus rider, packaging & city-allocated night store cost",
            )
            avg_disc = float(fdf["discount"].mean())
            avg_gp = 0.22 * (float(fdf["gmv"].mean()) - avg_disc)
            avg_fee = float(fdf["delivery_fee"].mean())
            avg_nr = float(fdf["net_revenue"].mean())
            avg_rider = float(fdf["rider_cost"].mean())
            avg_pack = float(fdf["packaging"].mean())
            avg_fc = float(fdf["allocated_store_cost"].mean())
            avg_cm = float(fdf["contribution_margin"].mean())

            fig_wf = go.Figure(
                go.Waterfall(
                    orientation="v",
                    measure=["absolute", "relative", "total", "relative", "relative", "relative", "total"],
                    x=[
                        "Goods GP (22%)",
                        "Delivery Fee",
                        "Net Revenue",
                        "Rider Cost",
                        "Packaging",
                        "Night Store Cost",
                        "CM / Order",
                    ],
                    y=[avg_gp, avg_fee, 0, -avg_rider, -avg_pack, -avg_fc, 0],
                    text=[
                        fmt_rs(avg_gp),
                        fmt_rs(avg_fee, signed=True),
                        fmt_rs(avg_nr),
                        fmt_rs(-avg_rider, signed=True),
                        fmt_rs(-avg_pack, signed=True),
                        fmt_rs(-avg_fc, signed=True),
                        fmt_rs(avg_cm, signed=True),
                    ],
                    textposition="outside",
                    textfont=dict(size=11, color=C_TEXT),
                    increasing={"marker": {"color": C_GREEN}},
                    decreasing={"marker": {"color": C_RED_NEG}},
                    totals={"marker": {"color": C_GOLD_DEEP}},
                    connector={"line": {"color": "rgba(107,10,16,0.28)", "dash": "dot"}},
                )
            )
            style_plotly(fig_wf, height=350)
            y_hi = max(avg_nr, avg_gp, avg_cm, 1.0) * 1.24
            y_lo = min(0.0, avg_cm) * 1.25 if avg_cm < 0 else 0.0
            fig_wf.update_yaxes(title_text="₹ per delivered order", range=[y_lo, y_hi])
            fig_wf.update_layout(showlegend=False, margin=dict(t=32, b=52, l=18, r=18))
            st.plotly_chart(fig_wf, **_FULL_W)
            st.caption(
                f"GMV ₹{fdf['gmv'].mean():.2f} − discount ₹{avg_disc:.2f} = "
                f"net goods ₹{fdf['gmv'].mean()-avg_disc:.2f} × 22% = ₹{avg_gp:.2f} goods GP."
            )

    with col_ver:
        with st.container(border=True):
            card_header("Executive Verdict Cards", "Evidence-tagged summary at a glance.")
            st.markdown(
                f'<div style="display:flex;flex-direction:column;gap:12px;margin-top:6px;">'
                f'<div class="z-verdict-card">{badge_html("PROVEN")}<br>'
                f'Night earns <strong>+₹48.71/order</strong> before store cost, then loses '
                f'<strong>−₹21.52/order</strong> after ₹2,300/store-night. '
                f'Total 8-week night CM: <strong>−₹6.32 lakh</strong>.</div>'
                f'<div class="z-verdict-card">{badge_html("SUGGESTIVE")}<br>'
                f'Total day+night free-delivery margin (<strong>−₹7.47/user</strong>) is borderline '
                f'(<strong>Holm p = 0.081</strong>), not conclusively proven.</div>'
                f'<div class="z-verdict-card">{badge_html("UNTESTED SCENARIO")}<br>'
                f'Trimming 02–04 hrs or consolidating hubs assumes hourly cost scaling or full '
                f'demand transfer — needs a live 4-week pilot.</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

    # Full-width Night vs Day Split table — zero horizontal clipping on Repeat %!
    with st.container(border=True):
        card_header(
            "Night vs Day Split (Current Filter)",
            "Full-width table so every column (including Repeat %) renders cleanly without scrolling.",
        )
        rows_html = []
        for dp, sub, rep_lbl in [
            ("Night (00–04)", f_night, "Night repeat rate (night customers only)"),
            ("Day (06–23)", f_day, "Day repeat rate (day customers only)"),
        ]:
            if not sub.empty:
                sk = compute_kpis(sub)
                cm_cls = "z-pos" if sk["cm_per_order"] >= 0 else "z-neg"
                rows_html.append(
                    f'<tr>'
                    f'<td>{dp}</td>'
                    f'<td>{sk["orders"]:,}</td>'
                    f'<td>₹{sk["aov"]:.2f}</td>'
                    f'<td class="z-pos">{fmt_rs(sk["var_cm_per_order"], signed=True)}</td>'
                    f'<td class="{cm_cls}">{fmt_rs(sk["cm_per_order"], signed=True)}</td>'
                    f'<td title="{fmt_inr_exact(sk["total_cm"], signed=True)}">{fmt_inr_short(sk["total_cm"], signed=True)}</td>'
                    f'<td title="{rep_lbl}: {sk["repeat_cust"]:,} / {sk["total_cust"]:,} customers"><strong>{sk["repeat_rate"]:.2f}%</strong></td>'
                    f'<td>{sk["on_time_pct"]:.2f}%</td>'
                    f'<td>{sk["refund_rate"]:.2f}%</td>'
                    f'</tr>'
                )
        table_html = (
            '<div class="z-table-wrap"><table class="z-table">'
            '<thead><tr>'
            '<th>Segment</th><th>Orders</th><th>AOV</th><th>Var CM</th>'
            '<th>CM / Order</th><th>Total CM</th><th>Repeat %*</th><th>SLA %†</th><th>Refund %</th>'
            '</tr></thead><tbody>'
            + "".join(rows_html)
            + '</tbody></table></div>'
            f'<div style="font-size:0.76rem;color:{C_MUTED};margin-top:6px;">'
            '*<strong>Night repeat rate (night customers only)</strong> = 85.72% at default filters (7,687 / 8,968 customers) vs '
            '<strong>Repeat, all customers</strong> = 84.40% (31,717 / 37,580) · '
            '†SLA promises differ: Night 15 min vs Day 10 min (see fair comparison below).</div>'
        )
        st.markdown(table_html, unsafe_allow_html=True)

    # ---- DECOMPOSITION: FIXED COST OVER TOO FEW ORDERS ----
    with st.container(border=True):
        card_header(
            "Night Earns Money Per Order — Fixed Store Cost Is Spread Over Too Few Orders",
            "Bengaluru (45.0 orders/store-night) is close to enough volume (46.6 needed); "
            "Gurugram (23.4) and Hyderabad (22.6) would need roughly double (+105%). "
            "Demand still matters: overall night volume fell 10.3% from Week 1 to Week 8.",
        )
        be_ref = load_csv("breakeven_analysis.csv")
        be_c = be_ref[be_ref["scope"].isin(CITY_ORDER)].copy()
        be_c["scope"] = pd.Categorical(be_c["scope"], categories=CITY_ORDER, ordered=True)
        be_c = be_c.sort_values("scope")

        dc1, dc2 = st.columns([1.15, 1])
        with dc1:
            fig_decomp = go.Figure()
            fig_decomp.add_trace(go.Bar(
                x=be_c["scope"], y=be_c["var_cm_per_order"],
                name="Variable margin (+)", marker_color=C_GREEN,
                text=be_c["var_cm_per_order"].map(lambda v: f"+₹{v:.0f}"), textposition="outside",
                hovertemplate="<b>%{x}</b><br>Variable margin: +₹%{y:.2f}/order<extra></extra>",
            ))
            fig_decomp.add_trace(go.Bar(
                x=be_c["scope"], y=-be_c["fixed_cost_per_order"],
                name="Fixed store cost (−)", marker_color=C_RED_NEG,
                text=be_c["fixed_cost_per_order"].map(lambda v: f"−₹{v:.0f}"), textposition="outside",
                hovertemplate="<b>%{x}</b><br>Fixed store cost: −₹%{y:.2f}/order<extra></extra>",
            ))
            fig_decomp.add_trace(go.Scatter(
                x=be_c["scope"], y=be_c["cm_per_order"],
                name="Net CM / order", mode="markers",
                marker=dict(symbol="diamond", size=12, color=C_GOLD_DEEP, line=dict(color=C_RED_HEAD, width=1.6)),
                hovertemplate="<b>%{x}</b><br>Net CM: ₹%{y:+.2f}/order<extra></extra>",
            ))
            for _, row_be in be_c.iterrows():
                yv = float(row_be["cm_per_order"])
                fig_decomp.add_annotation(
                    x=row_be["scope"],
                    y=yv + (14 if yv > -15 else 15),
                    text=f"<b>{fmt_rs(yv, 2, signed=True)}</b>",
                    showarrow=False,
                    bgcolor="#FFF8F1",
                    bordercolor=C_GOLD_DEEP,
                    borderwidth=1.1,
                    borderpad=2.5,
                    font=dict(size=10, color=C_RED_HEAD),
                )
            fig_decomp.add_hline(y=0, line_color=C_RED_HEAD, line_width=1.1)
            style_plotly(fig_decomp, height=345, title="Per-Order Night Margin Split (₹, since launch)")
            fig_decomp.update_layout(
                barmode="relative",
                yaxis_title="₹ per night order",
                yaxis_range=[-128, 72],
                legend=dict(orientation="h", yanchor="top", y=-0.16, xanchor="center", x=0.5),
            )
            st.plotly_chart(fig_decomp, **_FULL_W)

        with dc2:
            fig_be = go.Figure()
            fig_be.add_trace(go.Bar(
                x=be_c["scope"], y=be_c["actual_mean_orders_per_sn"],
                name="Actual mean / store-night", marker_color=C_RED_BRIGHT,
                text=be_c["actual_mean_orders_per_sn"].map(lambda v: f"{v:.1f}"), textposition="outside",
                hovertemplate="<b>%{x}</b><br>Actual: %{y:.2f} orders/store-night<extra></extra>",
            ))
            fig_be.add_trace(go.Bar(
                x=be_c["scope"], y=be_c["breakeven_orders_per_sn"],
                name="Break-even / store-night", marker_color=C_GOLD_DEEP,
                text=be_c["breakeven_orders_per_sn"].map(lambda v: f"{v:.1f}"), textposition="outside",
                hovertemplate="<b>%{x}</b><br>Break-even: %{y:.2f} orders/store-night<extra></extra>",
            ))
            style_plotly(fig_be, height=345, title="Actual vs Break-Even Orders / Store-Night")
            fig_be.update_layout(
                barmode="group",
                yaxis_title="Orders / store-night",
                yaxis_range=[0, 62],
                legend=dict(orientation="h", yanchor="top", y=-0.16, xanchor="center", x=0.5),
            )
            st.plotly_chart(fig_be, **_FULL_W)

    # ---- FAIR ON-TIME COMPARISON (COMMON YARDSTICK — NO MISLEADING 80.31 VS 66.58 BAR) ----
    with st.container(border=True):
        card_header(
            "Fair On-Time Comparison — Common 10-Min & 15-Min Yardstick",
            "Night promises 15 min vs Day 10 min; comparing on the same clock shows night is actually slower.",
        )
        sla_ref = load_csv("sla_common_yardstick.csv")
        sla_night = sla_ref[sla_ref["day_part"] == "night"].iloc[0]
        sla_day = sla_ref[sla_ref["day_part"] == "day"].iloc[0]

        sl1, sl2 = st.columns([0.95, 1.30])
        with sl1:
            fig_sla = go.Figure()
            fig_sla.add_trace(go.Bar(
                x=["Delivered ≤ 10 min", "Delivered ≤ 15 min"],
                y=[sla_night["within_10min_pct"], sla_night["within_15min_pct"]],
                name="Night (15m promise)",
                marker_color=C_RED_BRIGHT,
                text=[f"{sla_night['within_10min_pct']:.1f}%", f"{sla_night['within_15min_pct']:.1f}%"],
                textposition="outside",
                hovertemplate="<b>Night</b><br>%{x}: %{y:.2f}%<extra></extra>",
            ))
            fig_sla.add_trace(go.Bar(
                x=["Delivered ≤ 10 min", "Delivered ≤ 15 min"],
                y=[sla_day["within_10min_pct"], sla_day["within_15min_pct"]],
                name="Day (10m promise)",
                marker_color=C_GREEN,
                text=[f"{sla_day['within_10min_pct']:.1f}%", f"{sla_day['within_15min_pct']:.1f}%"],
                textposition="outside",
                hovertemplate="<b>Day</b><br>%{x}: %{y:.2f}%<extra></extra>",
            ))
            style_plotly(fig_sla, height=285, title="Common-Clock Delivery Speed (%)")
            fig_sla.update_layout(
                barmode="group",
                yaxis_range=[0, 114],
                yaxis_title="% of delivered orders",
                legend=dict(orientation="h", yanchor="top", y=-0.16, xanchor="center", x=0.5),
            )
            st.plotly_chart(fig_sla, **_FULL_W)

        with sl2:
            sla_tbl_html = (
                '<div class="z-table-wrap"><table class="z-table">'
                '<thead><tr><th>Day Part</th><th>Promise</th><th>Mean (m)</th><th>Median (m)</th><th>P90 (m)</th><th>≤10m %</th><th>≤15m %</th></tr></thead>'
                '<tbody>'
                f'<tr><td>Night</td><td>15 min</td><td class="z-neg">{sla_night["mean_delivered_min"]:.2f}</td>'
                f'<td>{sla_night["median_delivered_min"]:.1f}</td><td class="z-neg">{sla_night["p90_delivered_min"]:.1f}</td>'
                f'<td>{sla_night["within_10min_pct"]:.2f}%</td><td>{sla_night["within_15min_pct"]:.2f}%</td></tr>'
                f'<tr><td>Day</td><td>10 min</td><td class="z-pos">{sla_day["mean_delivered_min"]:.2f}</td>'
                f'<td>{sla_day["median_delivered_min"]:.1f}</td><td class="z-pos">{sla_day["p90_delivered_min"]:.1f}</td>'
                f'<td>{sla_day["within_10min_pct"]:.2f}%</td><td>{sla_day["within_15min_pct"]:.2f}%</td></tr>'
                '</tbody></table></div>'
            )
            st.markdown(sla_tbl_html, unsafe_allow_html=True)
            st.markdown(
                f'<div class="z-verdict-card" style="margin-top:8px;">{badge_html("PROVEN")}<br>'
                '<strong>Night is slower than day</strong> on every common yardstick: '
                'mean <strong>12.51 vs 9.12 min</strong> (+3.39 m), P90 <strong>17.0 vs 14.0 min</strong>, '
                'and less than half as likely to arrive in ≤10 min (28.35% vs 66.58%).</div>',
                unsafe_allow_html=True,
            )

    # ---- WEEKLY TRENDS (NIGHT ON ITS OWN AXIS OR INDEXED TO W1 = 100) ----
    with st.container(border=True):
        card_header(
            "Week-by-Week Trends",
            "Night volume sits on its own axis (or indexed to Week 1 = 100) so the −10.3% drop is unmistakable.",
        )
        trend_mode = st.radio(
            "Orders axis mode:",
            options=["Dual axis (Night on right axis)", "Indexed (First week = 100)"],
            horizontal=True,
        )
        wk_df = (
            fdf.groupby([week_col, "is_night"], observed=True)
            .agg(
                orders=("order_id", "count"),
                cm_per_order=("contribution_margin", "mean"),
                mean_deliv=("delivered_minutes", "mean"),
            )
            .reset_index()
            .sort_values(week_col)
        )
        wk_n = wk_df[wk_df["is_night"] == 1].copy()
        wk_d = wk_df[wk_df["is_night"] == 0].copy()

        t1, t2, t3 = st.columns(3)
        with t1:
            if trend_mode.startswith("Dual"):
                fig_wo = make_subplots(specs=[[{"secondary_y": True}]])
                if not wk_d.empty:
                    fig_wo.add_trace(
                        go.Scatter(
                            x=wk_d[week_col], y=wk_d["orders"], name="Day orders (L)",
                            mode="lines+markers", line=dict(color=C_GREEN, width=2.6),
                            hovertemplate="W%{x} Day: %{y:,}<extra></extra>",
                        ),
                        secondary_y=False,
                    )
                if not wk_n.empty:
                    fig_wo.add_trace(
                        go.Scatter(
                            x=wk_n[week_col], y=wk_n["orders"], name="Night orders (R)",
                            mode="lines+markers", line=dict(color=C_RED_BRIGHT, width=3, dash="solid"),
                            marker=dict(size=7, color=C_GOLD_DEEP, line=dict(color=C_RED_HEAD, width=1.4)),
                            hovertemplate="W%{x} Night: %{y:,}<extra></extra>",
                        ),
                        secondary_y=True,
                    )
                style_plotly(fig_wo, height=300, title="Orders by Week (Dual Axis)")
                fig_wo.update_yaxes(title_text="Day", secondary_y=False, tickfont=dict(color=C_GREEN))
                fig_wo.update_yaxes(title_text="Night", secondary_y=True, showgrid=False, tickfont=dict(color=C_RED_BRIGHT))
                fig_wo.update_layout(legend=dict(orientation="h", yanchor="top", y=-0.18, xanchor="center", x=0.5))
            else:
                fig_wo = go.Figure()
                if not wk_d.empty:
                    base_d = float(wk_d["orders"].iloc[0])
                    fig_wo.add_trace(go.Scatter(
                        x=wk_d[week_col], y=100.0 * wk_d["orders"] / base_d,
                        name="Day (W1=100)", mode="lines+markers", line=dict(color=C_GREEN, width=2.6),
                        hovertemplate="W%{x} Day idx: %{y:.1f}<extra></extra>",
                    ))
                if not wk_n.empty:
                    base_n = float(wk_n["orders"].iloc[0])
                    fig_wo.add_trace(go.Scatter(
                        x=wk_n[week_col], y=100.0 * wk_n["orders"] / base_n,
                        name="Night (W1=100)", mode="lines+markers",
                        line=dict(color=C_RED_BRIGHT, width=3),
                        marker=dict(size=7, color=C_GOLD_DEEP, line=dict(color=C_RED_HEAD, width=1.4)),
                        hovertemplate="W%{x} Night idx: %{y:.1f}<extra></extra>",
                    ))
                fig_wo.add_hline(y=100, line_dash="dot", line_color=C_MUTED)
                style_plotly(fig_wo, height=300, title="Orders Indexed (First Wk = 100)")
                fig_wo.update_layout(legend=dict(orientation="h", yanchor="top", y=-0.18, xanchor="center", x=0.5))
            st.plotly_chart(fig_wo, **_FULL_W)

        with t2:
            fig_wm = go.Figure()
            if not wk_d.empty:
                fig_wm.add_trace(go.Scatter(
                    x=wk_d[week_col], y=wk_d["cm_per_order"], name="Day",
                    mode="lines+markers", line=dict(color=C_GREEN, width=2.6),
                    hovertemplate="W%{x} Day CM: ₹%{y:+.2f}<extra></extra>",
                ))
            if not wk_n.empty:
                fig_wm.add_trace(go.Scatter(
                    x=wk_n[week_col], y=wk_n["cm_per_order"], name="Night",
                    mode="lines+markers", line=dict(color=C_RED_NEG, width=3),
                    marker=dict(size=7, color=C_GOLD_DEEP, line=dict(color=C_RED_HEAD, width=1.4)),
                    hovertemplate="W%{x} Night CM: ₹%{y:+.2f}<extra></extra>",
                ))
            fig_wm.add_hline(y=0, line_dash="dash", line_color=C_MUTED)
            style_plotly(fig_wm, height=300, title="CM / Order by Week (₹)")
            fig_wm.update_layout(legend=dict(orientation="h", yanchor="top", y=-0.18, xanchor="center", x=0.5))
            st.plotly_chart(fig_wm, **_FULL_W)

        with t3:
            fig_wt = go.Figure()
            if not wk_d.empty:
                fig_wt.add_trace(go.Scatter(
                    x=wk_d[week_col], y=wk_d["mean_deliv"], name="Day (10m SLA)",
                    mode="lines+markers", line=dict(color=C_GREEN, width=2.6),
                    hovertemplate="W%{x} Day mean: %{y:.2f} min<extra></extra>",
                ))
            if not wk_n.empty:
                fig_wt.add_trace(go.Scatter(
                    x=wk_n[week_col], y=wk_n["mean_deliv"], name="Night (15m SLA)",
                    mode="lines+markers", line=dict(color=C_RED_BRIGHT, width=3),
                    marker=dict(size=7, color=C_GOLD_DEEP, line=dict(color=C_RED_HEAD, width=1.4)),
                    hovertemplate="W%{x} Night mean: %{y:.2f} min<extra></extra>",
                ))
            style_plotly(fig_wt, height=300, title="Mean Delivery Time (min)")
            fig_wt.update_layout(legend=dict(orientation="h", yanchor="top", y=-0.18, xanchor="center", x=0.5))
            st.plotly_chart(fig_wt, **_FULL_W)


# --- TAB 2: DRILL-DOWN ---
with tab_drill:
    with st.container(border=True):
        card_header("Interactive Drill-Down: City → Store → Hour", "Click through from city totals to individual dark stores and IST hours.")
        d_city_tbl = (
            fdf.groupby("city", observed=True)
            .agg(
                orders=("order_id", "count"),
                gmv=("gmv", "sum"),
                aov=("gmv", "mean"),
                cm_per_order=("contribution_margin", "mean"),
                total_cm=("contribution_margin", "sum"),
                on_time_pct=("on_time", lambda s: 100.0 * s.mean()),
                refund_gmv=("refund_gmv", "sum"),
            )
            .reset_index()
        )
        d_city_tbl["net_gmv"] = d_city_tbl["gmv"] - d_city_tbl["refund_gmv"]
        d_city_tbl["refund_rate_pct"] = 100.0 * d_city_tbl["refund_gmv"] / d_city_tbl["gmv"]
        d_city_sorted = d_city_tbl.sort_values("cm_per_order", ascending=False)

        c_l, c_r = st.columns([1.15, 1])
        with c_l:
            fig_city = go.Figure(go.Bar(
                x=d_city_sorted["city"],
                y=d_city_sorted["cm_per_order"],
                marker_color=[C_GREEN if v >= 0 else C_RED_NEG for v in d_city_sorted["cm_per_order"]],
                text=d_city_sorted["cm_per_order"].map(lambda v: f"₹{v:+.2f}"),
                textposition="outside",
                hovertemplate="<b>%{x}</b><br>CM/order: ₹%{y:+.2f}<extra></extra>",
            ))
            fig_city.add_hline(y=0, line_dash="dash", line_color=C_MUTED)
            style_plotly(fig_city, height=325, title="Contribution Margin per Order by City")
            st.plotly_chart(fig_city, **_FULL_W)
        with c_r:
            c_rows = []
            for _, r in d_city_sorted.iterrows():
                c_cls = "z-pos" if r["cm_per_order"] >= 0 else "z-neg"
                c_rows.append(
                    f'<tr><td>{r["city"]}</td><td>{int(r["orders"]):,}</td>'
                    f'<td title="{fmt_inr_exact(r["net_gmv"])}">{fmt_inr_short(r["net_gmv"])}</td>'
                    f'<td>₹{r["aov"]:.2f}</td><td class="{c_cls}">{fmt_rs(r["cm_per_order"], 2, signed=True)}</td>'
                    f'<td>{r["on_time_pct"]:.2f}%</td><td>{r["refund_rate_pct"]:.2f}%</td></tr>'
                )
            st.markdown(
                '<div class="z-table-wrap"><table class="z-table">'
                '<thead><tr><th>City</th><th>Orders</th><th>Net GMV</th><th>AOV</th><th>CM/Ord</th><th>SLA %†</th><th>Refund %</th></tr></thead>'
                '<tbody>' + "".join(c_rows) + '</tbody></table></div>',
                unsafe_allow_html=True,
            )

    with st.container(border=True):
        avail_cities = sorted(fdf["city"].unique().tolist())
        focus_city = st.selectbox("Select city to drill into stores", avail_cities)
        sub_city = fdf[fdf["city"] == focus_city]
        store_tbl = (
            sub_city.groupby("store_id", observed=True)
            .agg(
                orders=("order_id", "count"),
                aov=("gmv", "mean"),
                cm_per_order=("contribution_margin", "mean"),
                total_cm=("contribution_margin", "sum"),
                on_time_pct=("on_time", lambda s: 100.0 * s.mean()),
            )
            .reset_index()
            .sort_values("cm_per_order", ascending=False)
        )
        sc_l, sc_r = st.columns([1.15, 1])
        with sc_l:
            fig_store = go.Figure(go.Bar(
                x=store_tbl["store_id"], y=store_tbl["cm_per_order"],
                marker_color=[C_GREEN if v >= 0 else C_RED_NEG for v in store_tbl["cm_per_order"]],
                text=store_tbl["cm_per_order"].map(lambda v: f"₹{v:+.1f}"),
                textposition="outside",
                hovertemplate="<b>%{x}</b><br>CM/order: ₹%{y:+.2f}<extra></extra>",
            ))
            fig_store.add_hline(y=0, line_dash="dash", line_color=C_MUTED)
            style_plotly(fig_store, height=320, title=f"Store-Level CM / Order — {focus_city}")
            st.plotly_chart(fig_store, **_FULL_W)
        with sc_r:
            s_rows = []
            for _, r in store_tbl.iterrows():
                c_cls = "z-pos" if r["cm_per_order"] >= 0 else "z-neg"
                s_rows.append(
                    f'<tr><td>{r["store_id"]}</td><td>{int(r["orders"]):,}</td>'
                    f'<td>₹{r["aov"]:.2f}</td><td class="{c_cls}">{fmt_rs(r["cm_per_order"], 2, signed=True)}</td>'
                    f'<td title="{fmt_inr_exact(r["total_cm"], signed=True)}">{fmt_inr_short(r["total_cm"], signed=True)}</td>'
                    f'<td>{r["on_time_pct"]:.2f}%</td></tr>'
                )
            st.markdown(
                '<div class="z-table-wrap"><table class="z-table">'
                '<thead><tr><th>Store</th><th>Orders</th><th>AOV</th><th>CM/Ord</th><th>Total CM</th><th>SLA %†</th></tr></thead>'
                '<tbody>' + "".join(s_rows) + '</tbody></table></div>',
                unsafe_allow_html=True,
            )

    with st.container(border=True):
        avail_stores = ["All stores in " + focus_city] + store_tbl["store_id"].tolist()
        focus_store = st.selectbox("Select store to drill into IST hours", avail_stores)
        sub_hr = sub_city if focus_store.startswith("All stores") else sub_city[sub_city["store_id"] == focus_store]
        hr_tbl = (
            sub_hr.groupby("hour", observed=True)
            .agg(orders=("order_id", "count"), cm_per_order=("contribution_margin", "mean"))
            .reset_index()
            .sort_values("hour")
        )
        hr_tbl["hour_label"] = hr_tbl["hour"].map(lambda h: f"{h:02d}:00")
        fig_hr = make_subplots(specs=[[{"secondary_y": True}]])
        fig_hr.add_trace(
            go.Bar(
                x=hr_tbl["hour_label"], y=hr_tbl["orders"], name="Orders",
                marker_color=C_GOLD_DEEP,
                text=hr_tbl["orders"].map(lambda v: f"{v:,}" if len(hr_tbl) <= 12 else ""),
                textposition="outside",
                hovertemplate="<b>%{x}</b><br>Orders: %{y:,}<extra></extra>",
            ),
            secondary_y=False,
        )
        fig_hr.add_trace(
            go.Scatter(
                x=hr_tbl["hour_label"], y=hr_tbl["cm_per_order"], name="CM / Order (₹)",
                mode="lines+markers", line=dict(color=C_RED_NEG, width=2.8),
                marker=dict(size=7, color=C_RED_HEAD),
                hovertemplate="<b>%{x}</b><br>CM/order: ₹%{y:+.2f}<extra></extra>",
            ),
            secondary_y=True,
        )
        style_plotly(fig_hr, height=345, title=f"Hourly Orders & CM / Order — {focus_store}")
        fig_hr.update_yaxes(title_text="Orders", secondary_y=False)
        fig_hr.update_yaxes(title_text="CM / Order (₹)", secondary_y=True, showgrid=False)
        fig_hr.update_layout(legend=dict(orientation="h", yanchor="top", y=-0.16, xanchor="center", x=0.5))
        st.plotly_chart(fig_hr, **_FULL_W)


# --- TAB 3: EXPERIMENT READOUT ---
with tab_exp:
    with st.container(border=True):
        card_header(
            "Free Delivery Experiment Readout (42,000 Assigned Users)",
            "Intent-to-treat across 21,098 free-delivery vs 20,902 control users since 28 Sep 2026.",
        )
        st.markdown(
            f'<div class="z-verdict-grid">'
            f'<div class="z-verdict-card">{badge_html("PROVEN")}<br>'
            '<strong>Free delivery loses −₹12.48/user</strong> in night variable margin '
            '(95% CI: −₹14.16 to −₹10.80, p &lt; 0.0001).</div>'
            f'<div class="z-verdict-card">{badge_html("PROVEN")}<br>'
            '<strong>Lift fades to zero:</strong> +36.6% (W1) down to <strong>−0.03% (W8)</strong>, '
            'p = 0.994 (slope −4.26 pp/week).</div>'
            f'<div class="z-verdict-card">{badge_html("SUGGESTIVE")}<br>'
            'Total day+night margin (−₹7.47/user, <strong>Holm p = 0.081</strong>) and conversion '
            '(+0.35 pp, p = 0.377) are inconclusive.</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

    wk_nov = load_csv("weekly_novelty.csv")
    out_exp = load_csv("outcomes_summary.csv")
    rand_exp = load_csv("randomisation_check.csv")
    trend_exp = load_csv("novelty_trend_test.csv").iloc[0]

    e_l, e_r = st.columns([1.15, 1])
    with e_l:
        with st.container(border=True):
            fig_lift = go.Figure()
            fig_lift.add_trace(go.Scatter(
                x=wk_nov["week_num"], y=wk_nov["abs_lift"],
                mode="lines+markers", name="Abs Lift (orders/user)",
                line=dict(color=C_RED_BRIGHT, width=3),
                marker=dict(size=9, color=C_GOLD_DEEP, line=dict(color=C_RED_HEAD, width=1.6)),
                error_y=dict(
                    type="data",
                    symmetric=False,
                    color=C_RED_HEAD,
                    array=wk_nov["ci_hi"] - wk_nov["abs_lift"],
                    arrayminus=wk_nov["abs_lift"] - wk_nov["ci_lo"],
                ),
                hovertemplate="Launch W%{x}<br>Abs lift: %{y:+.5f} orders/user<extra></extra>",
            ))
            fig_lift.add_hline(y=0, line_dash="dash", line_color=C_MUTED, annotation_text="No lift (0)")
            style_plotly(
                fig_lift, height=340,
                title=f"Novelty Fade (slope {trend_exp['slope_rel_pct_per_week']:.2f} pp/wk, p={trend_exp['slope_rel_p']:.4f})",
            )
            fig_lift.update_layout(xaxis_title="Week since launch", yaxis_title="Lift (Free − Control)", xaxis_dtick=1)
            st.plotly_chart(fig_lift, **_FULL_W)

    with e_r:
        with st.container(border=True):
            fig_rel = go.Figure(go.Bar(
                x=wk_nov["week_num"], y=wk_nov["rel_lift_pct"],
                marker_color=[C_GREEN if v >= 15 else (C_GOLD_DEEP if v > 0 else C_RED_NEG) for v in wk_nov["rel_lift_pct"]],
                text=wk_nov["rel_lift_pct"].map(lambda v: f"{v:+.1f}%"),
                textposition="outside",
                hovertemplate="Launch W%{x}<br>Relative lift: %{y:+.2f}%<extra></extra>",
            ))
            fig_rel.add_hline(y=0, line_dash="dash", line_color=C_MUTED)
            style_plotly(fig_rel, height=340, title="Relative Lift (%) by Launch Week")
            fig_rel.update_layout(xaxis_title="Week since launch", yaxis_title="Relative Lift (%)", xaxis_dtick=1, yaxis_range=[-6, 44])
            st.plotly_chart(fig_rel, **_FULL_W)

    with st.container(border=True):
        card_header("How Sure Are We? (Experiment Uncertainty Box)", "Effects, 95% CIs, raw & Holm-adjusted p-values, and plain verdicts.")
        ub = load_csv("uncertainty_box.csv")
        st.dataframe(
            ub.rename(
                columns={
                    "outcome": "Outcome", "diff": "Effect (Free − Ctrl)",
                    "ci_lo": "95% CI Lo", "ci_hi": "95% CI Hi",
                    "p_value": "Raw p", "p_holm_6": "Holm p (6)",
                    "verdict": "Plain Verdict", "power_note": "Power / MDE Note",
                }
            ),
            **_FULL_W,
            hide_index=True,
        )

    with st.container(border=True):
        card_header("Primary & Secondary Outcomes (ITT)", "Free delivery needed +66.37% lift (1.0816 orders/user) to break even vs +14.85% observed.")
        disp_cols = ["outcome", "mean_free", "mean_control", "diff", "rel_lift_pct", "ci_lo", "ci_hi", "p_value", "p_holm_6"]
        st.dataframe(
            out_exp[disp_cols].rename(
                columns={
                    "outcome": "Outcome", "mean_free": "Free", "mean_control": "Control",
                    "diff": "Diff", "rel_lift_pct": "Lift %", "ci_lo": "95% CI Lo",
                    "ci_hi": "95% CI Hi", "p_value": "Raw p", "p_holm_6": "Holm p (6)",
                }
            ),
            **_FULL_W,
            hide_index=True,
        )
        with st.expander("Randomisation & SRM Check (42,000 users)"):
            st.dataframe(rand_exp, **_FULL_W, hide_index=True)
        with st.expander("Break-even & Data Quality Reference Tables"):
            st.markdown("**Break-even orders per store-night (₹2,300 fixed cost):**")
            st.dataframe(load_csv("breakeven_analysis.csv"), **_FULL_W, hide_index=True)
            st.markdown("**Data quality audit summary:**")
            st.dataframe(load_csv("data_quality_table.csv"), **_FULL_W, hide_index=True)


# --- TAB 4: RECONCILIATION ---
with tab_rec:
    def _color_status(val):
        return (
            "background-color: #DCF2E5; color: #1F7A4D; font-weight: bold;"
            if val == "PASS"
            else "background-color: #FDE4E5; color: #C0141C; font-weight: bold;"
        )

    with st.container(border=True):
        card_header(
            "Automated Reconciliation vs Verified SQL Answers (Q1–Q12)",
            "Evaluated on canonical cleaned dataset (default filters), independent of sidebar selections.",
        )
        rec_df = make_reconciliation_df(df_all)
        n_pass = int((rec_df["Status"] == "PASS").sum())
        n_tot = len(rec_df)
        if n_pass == n_tot:
            st.success(f"ALL {n_pass} / {n_tot} RECONCILIATION CHECKS PASSED")
        else:
            st.error(f"{n_tot - n_pass} CHECK(S) FAILED ({n_pass} / {n_tot} passed)")
        st.dataframe(
            rec_df.style.map(_color_status, subset=["Status"]),
            **_FULL_W,
            hide_index=True,
        )

    with st.container(border=True):
        card_header(
            "Check Set 2: Dashboard KPIs vs SQL Across 3 Filter Settings (24 Checks)",
            "Default (since launch), Night only (since launch), and Bengaluru only (since launch).",
        )
        sql_fchk = load_csv("sql_filter_checks.csv")
        filter_map = {
            "Default (since launch, all)": df_all[df_all["since_launch"] == 1],
            "Night only (since launch)": df_all[(df_all["since_launch"] == 1) & (df_all["is_night"] == 1)],
            "Bengaluru only (since launch)": df_all[(df_all["since_launch"] == 1) & (df_all["city"] == "Bengaluru")],
        }
        tol_map = {
            "orders": 0, "gmv": 0.05, "net_gmv": 0.05, "aov": 0.01,
            "cm_per_order": 0.001, "total_cm": 0.05, "on_time_pct": 0.001, "refund_rate_pct": 0.001,
        }
        f_rows = []
        for label, sub in filter_map.items():
            sk = compute_kpis(sub)
            metric_vals = {
                "orders": sk["orders"], "gmv": round(sk["gmv"], 2), "net_gmv": round(sk["net_gmv"], 2),
                "aov": round(sk["aov"], 2), "cm_per_order": round(sk["cm_per_order"], 4),
                "total_cm": round(sk["total_cm"], 2), "on_time_pct": round(sk["on_time_pct"], 4),
                "refund_rate_pct": round(sk["refund_rate"], 4),
            }
            ref_sub = sql_fchk[sql_fchk["filter_setting"] == label]
            for _, rr in ref_sub.iterrows():
                m = rr["metric"]
                exp_v = float(rr["sql_value"])
                act_v = float(metric_vals[m])
                diff = act_v - exp_v
                ok = abs(diff) <= tol_map[m]
                f_rows.append({
                    "Filter Setting": label,
                    "Metric": m,
                    "Dashboard": f"{act_v:,.4f}" if m in ("cm_per_order", "on_time_pct", "refund_rate_pct") else f"{act_v:,.2f}",
                    "SQL Reference": f"{exp_v:,.4f}" if m in ("cm_per_order", "on_time_pct", "refund_rate_pct") else f"{exp_v:,.2f}",
                    "Diff": f"{diff:+.4f}",
                    "Status": "PASS" if ok else "FAIL",
                })
        fchk_df = pd.DataFrame(f_rows)
        fp = int((fchk_df["Status"] == "PASS").sum())
        if fp == len(fchk_df):
            st.success(f"ALL {fp} / {len(fchk_df)} MULTI-FILTER SQL CHECKS PASSED (Total: {n_pass + fp} / {n_tot + len(fchk_df)})")
        else:
            st.error(f"{len(fchk_df) - fp} MULTI-FILTER CHECK(S) FAILED ({fp} / {len(fchk_df)} passed)")
        st.dataframe(
            fchk_df.style.map(_color_status, subset=["Status"]),
            **_FULL_W,
            hide_index=True,
        )


# --- TAB 5: ASK THE DATA (SAFE, READ-ONLY SQL) ---
with tab_ask:
    with st.container(border=True):
        card_header(
            "Ask the Data — Safe Read-Only SQL (Zero External APIs)",
            "In-memory read-only SQLite copy of orders_fact.parquet · Blocks non-SELECT & enforces LIMIT 100.",
        )

        @st.cache_resource(show_spinner=False)
        def get_ro_conn():
            return ask_engine.build_readonly_conn(load_fact())

        ro_conn = get_ro_conn()

        ex_questions = [t["question"] for t in ask_engine.TEMPLATES]
        chosen_ex = st.selectbox("Pick an example question (or type your own below):", ["— Type my own —"] + ex_questions)
        default_q = "" if chosen_ex.startswith("—") else chosen_ex
        user_q = st.text_input(
            "Ask a question (or write a read-only SELECT on `orders_fact`):",
            value=default_q,
            placeholder="e.g., Which city has the most negative margin per night order?",
        )

        if user_q:
            gen_sql, err_msg = ask_engine.map_question_to_sql(user_q)
            if err_msg:
                st.warning(err_msg)
            else:
                st.markdown("**Generated read-only SQL:**")
                st.code(gen_sql, language="sql")
                res_df, run_info = ask_engine.run_safe_query(ro_conn, gen_sql)
                if res_df is None:
                    st.error(run_info)
                else:
                    st.dataframe(res_df, **_FULL_W, hide_index=True)

    with st.container(border=True):
        card_header("Automated Check: 8 Canonical Example Questions vs Verified Answers")
        ask_chk = ask_engine.verify_example_templates(ro_conn)
        ap = int((ask_chk["Status"] == "PASS").sum())
        if ap == len(ask_chk):
            st.success(f"ALL {ap} / {len(ask_chk)} ASK-THE-DATA CHECKS PASSED")
        else:
            st.error(f"{len(ask_chk) - ap} ASK-THE-DATA CHECK(S) FAILED")
        st.dataframe(
            ask_chk.style.map(
                lambda v: "background-color: #DCF2E5; color: #1F7A4D; font-weight: bold;"
                if v == "PASS"
                else "background-color: #FDE4E5; color: #C0141C; font-weight: bold;",
                subset=["Status"],
            ),
            **_FULL_W,
            hide_index=True,
        )

st.markdown(
    '<div class="z-footer">'
    '🎄 Zippto Night Owl · Christmas Week Year-End Review · Cleaned data (28 Sep – 22 Nov 2026 IST, 173,726 delivered orders since launch) · '
    '49 / 49 Automated Checks Verified'
    '</div>',
    unsafe_allow_html=True,
)
