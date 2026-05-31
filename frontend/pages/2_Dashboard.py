import os
import sys
from datetime import date

import httpx
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from auth_utils import api_headers, require_auth, sidebar_user

BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")

st.set_page_config(page_title="Dashboard", layout="wide")
require_auth()
st.title("Finance Dashboard")


# ─── Fetch functions ──────────────────────────────────────────────────────────

@st.cache_data(ttl=60)
def fetch_summary(token: str, date_from=None, date_to=None):
    params = {}
    if date_from:
        params["date_from"] = str(date_from)
    if date_to:
        params["date_to"] = str(date_to)
    try:
        with httpx.Client(timeout=30) as c:
            r = c.get(
                f"{BACKEND_URL}/api/v1/transactions/summary",
                params=params,
                headers={"Authorization": f"Bearer {token}"},
            )
        r.raise_for_status()
        return r.json()
    except Exception as e:
        st.error(f"Could not load summary: {e}")
        return None


@st.cache_data(ttl=60)
def fetch_transactions(token: str, date_from=None, date_to=None, category=None):
    params = {"limit": 2000}
    if date_from:
        params["date_from"] = str(date_from)
    if date_to:
        params["date_to"] = str(date_to)
    if category:
        params["category"] = category
    try:
        with httpx.Client(timeout=30) as c:
            r = c.get(
                f"{BACKEND_URL}/api/v1/transactions/",
                params=params,
                headers={"Authorization": f"Bearer {token}"},
            )
        r.raise_for_status()
        return r.json()
    except Exception as e:
        st.error(f"Could not load transactions: {e}")
        return []


# ─── Sidebar ──────────────────────────────────────────────────────────────────

sidebar_user()

with st.sidebar:
    st.subheader("Filters")
    col1, col2 = st.columns(2)
    date_from = col1.date_input("From", value=None, key="date_from")
    date_to = col2.date_input("To", value=None, key="date_to")
    st.caption("Leave blank for all time")

    st.divider()
    st.subheader("Actions")
    if st.button("Validate & Annotate", help="Run validation and LLM categorization on all parsed transactions"):
        with st.spinner("Running…"):
            try:
                with httpx.Client(timeout=300) as c:
                    r = c.post(
                        f"{BACKEND_URL}/api/v1/transactions/validate-and-annotate",
                        headers=api_headers(),
                    )
                r.raise_for_status()
                result = r.json()
                st.success(f"Done — {result['annotated']} transactions annotated")
                st.cache_data.clear()
                st.rerun()
            except Exception as e:
                st.error(f"Failed: {e}")


token = st.session_state.get("token", "")
summary = fetch_summary(token, date_from or None, date_to or None)

if not summary:
    st.info("No data yet. Upload and process some statements first.")
    st.stop()

# ─── KPI cards ────────────────────────────────────────────────────────────────

c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Spend", f"₹{summary['total_debit']:,.0f}")
c2.metric("Total Income", f"₹{summary['total_credit']:,.0f}")
net = summary["net"]
c3.metric("Net", f"₹{net:,.0f}", delta_color="normal" if net >= 0 else "inverse")
c4.metric("Transactions", summary["transaction_count"])

st.divider()

# ─── Charts ───────────────────────────────────────────────────────────────────

months = summary.get("by_month", [])
categories = summary.get("by_category", [])

col_left, col_right = st.columns([3, 2])

with col_left:
    st.subheader("Monthly Cashflow")
    if months:
        df_months = pd.DataFrame(months)
        fig = go.Figure()
        fig.add_bar(x=df_months["month"], y=df_months["credit"], name="Income", marker_color="#2ecc71")
        fig.add_bar(x=df_months["month"], y=df_months["debit"], name="Spend", marker_color="#e74c3c")
        fig.update_layout(
            barmode="group",
            xaxis_title=None,
            yaxis_title="₹",
            legend=dict(orientation="h", yanchor="bottom", y=1.02),
            margin=dict(l=0, r=0, t=30, b=0),
            height=350,
        )
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No monthly data.")

with col_right:
    st.subheader("Spend by Category")
    if categories:
        df_cat = pd.DataFrame(categories)
        fig2 = px.pie(
            df_cat,
            values="amount",
            names="category",
            hole=0.45,
            color_discrete_sequence=px.colors.qualitative.Set3,
        )
        fig2.update_traces(textposition="inside", textinfo="percent+label")
        fig2.update_layout(
            showlegend=False,
            margin=dict(l=0, r=0, t=10, b=0),
            height=350,
        )
        st.plotly_chart(fig2, use_container_width=True)
    else:
        st.info("No category data.")

st.divider()

# ─── Transaction table ────────────────────────────────────────────────────────

st.subheader("Transactions")

with st.sidebar:
    cat_options = ["All"] + sorted({c["category"] for c in categories})
    selected_cat = st.selectbox("Category", cat_options)
    direction_opt = st.selectbox("Direction", ["All", "debit", "credit"])

txns = fetch_transactions(
    token,
    date_from or None,
    date_to or None,
    selected_cat if selected_cat != "All" else None,
)

if txns:
    df = pd.DataFrame(txns)
    if direction_opt != "All":
        df = df[df["direction"] == direction_opt]

    df["transaction_date"] = pd.to_datetime(df["transaction_date"])
    df["amount_fmt"] = df.apply(
        lambda r: f"{'▼' if r['direction'] == 'debit' else '▲'} ₹{r['amount']:,.2f}", axis=1
    )

    display_cols = ["transaction_date", "description_raw", "amount_fmt", "category", "subcategory", "parser_name"]
    rename = {
        "transaction_date": "Date",
        "description_raw": "Description",
        "amount_fmt": "Amount",
        "category": "Category",
        "subcategory": "Subcategory",
        "parser_name": "Source",
    }
    st.dataframe(
        df[display_cols].rename(columns=rename),
        use_container_width=True,
        hide_index=True,
        height=500,
    )
    st.caption(f"Showing {len(df):,} transactions")
else:
    st.info("No transactions match the current filters.")
