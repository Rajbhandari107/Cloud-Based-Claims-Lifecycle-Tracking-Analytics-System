"""
dashboard/app.py
----------------
Streamlit dashboard for the Claims Lifecycle Tracking & Analytics System.

Run:
  streamlit run dashboard/app.py
"""

import os
import sqlite3
from datetime import datetime

import pandas as pd
import streamlit as st

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH  = os.path.join(BASE_DIR, "..", "database", "claims.db")

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Claims Analytics",
    page_icon="shield",
    layout="wide",
)

st.markdown(
    """
    <style>
    div[data-testid="metric-container"] {
        background: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 10px;
        padding: 16px 20px;
    }
    div[data-testid="metric-container"] label {
        font-size: 0.82rem;
        color: #64748b;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------

@st.cache_resource
def get_connection():
    abs_path = os.path.abspath(DB_PATH)
    if not os.path.exists(abs_path):
        st.error(
            "Database not found at: " + abs_path + "\n\n"
            "Please run:\n"
            "1. python backend/app.py\n"
            "2. python producer/generator.py\n"
            "3. python processor/process.py"
        )
        st.stop()
    conn = sqlite3.connect(abs_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def load_claims(conn):
    return pd.read_sql_query(
        "SELECT * FROM claims ORDER BY created_time DESC", conn
    )


def load_events(conn):
    return pd.read_sql_query(
        "SELECT * FROM events ORDER BY timestamp DESC LIMIT 200", conn
    )

# ---------------------------------------------------------------------------
# Analytics helpers
# ---------------------------------------------------------------------------

def get_total(df):
    return len(df)


def get_pending(df):
    return int((df["status"] == "PENDING").sum())


def get_avg_settlement(df):
    mask = df["settled_time"].notna() & df["created_time"].notna()
    settled = df[mask].copy()
    if settled.empty:
        return None
    settled["c"] = pd.to_datetime(settled["created_time"])
    settled["s"] = pd.to_datetime(settled["settled_time"])
    hours = (settled["s"] - settled["c"]).dt.total_seconds() / 3600
    return round(hours.mean(), 1)


def get_approval_ratio(df):
    decided = df[df["status"].isin(["APPROVED", "REJECTED", "SETTLED"])]
    if decided.empty:
        return None
    approved = decided[decided["status"].isin(["APPROVED", "SETTLED"])]
    return round(len(approved) / len(decided) * 100, 1)


def get_status_counts(df):
    vc = df["status"].value_counts().reset_index()
    vc.columns = ["Status", "Count"]
    return vc

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    conn = get_connection()

    st.title("Claims Lifecycle Analytics")
    st.caption("Last refreshed: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    if st.button("Refresh"):
        st.cache_data.clear()
        st.rerun()

    st.divider()

    claims_df = load_claims(conn)

    if claims_df.empty:
        st.warning("No claims found. Run producer then processor first.")
        return

    # KPI cards
    st.subheader("Key Metrics")

    total   = get_total(claims_df)
    pending = get_pending(claims_df)
    avg_h   = get_avg_settlement(claims_df)
    appr    = get_approval_ratio(claims_df)

    avg_h_str = str(avg_h) + "h" if avg_h is not None else "N/A"
    appr_str  = str(appr) + "%" if appr is not None else "N/A"

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Total Claims",        total)
    k2.metric("Pending Claims",      pending)
    k3.metric("Avg Settlement Time", avg_h_str)
    k4.metric("Approval Ratio",      appr_str)

    st.divider()

    # Status distribution chart
    st.subheader("Claim Status Distribution")

    status_counts = get_status_counts(claims_df)

    col_left, col_right = st.columns([3, 2])

    with col_left:
        st.bar_chart(
            status_counts.set_index("Status"),
            height=320,
            use_container_width=True,
        )

    with col_right:
        st.markdown("**Status Breakdown**")
        for _, row in status_counts.iterrows():
            pct = round(row["Count"] / total * 100, 1)
            label = "- **" + str(row["Status"]) + "**: " + str(row["Count"]) + "  _(" + str(pct) + "%)_"
            st.markdown(label)

    st.divider()

    # Claims table
    st.subheader("All Claims")

    display_df = claims_df.copy()
    display_df["settlement_hours"] = None

    mask = display_df["settled_time"].notna() & display_df["created_time"].notna()
    if mask.any():
        c = pd.to_datetime(display_df.loc[mask, "created_time"])
        s = pd.to_datetime(display_df.loc[mask, "settled_time"])
        display_df.loc[mask, "settlement_hours"] = (
            (s - c).dt.total_seconds() / 3600
        ).round(1)

    display_df = display_df.rename(columns={
        "claim_id":         "Claim ID",
        "status":           "Status",
        "created_time":     "Created",
        "settled_time":     "Settled",
        "settlement_hours": "Settle Time (h)",
    })

    st.dataframe(display_df, use_container_width=True, hide_index=True)

    st.divider()

    with st.expander("Recent Raw Events (last 200)"):
        events_df = load_events(conn)
        st.dataframe(events_df, use_container_width=True, hide_index=True)

    st.caption("Claims Analytics System - SQLite + Streamlit")


if __name__ == "__main__":
    main()
