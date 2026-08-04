import streamlit as st
import sqlite3
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
import os
import sys
import io
from datetime import datetime

# ─── PATH SETUP ───
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "database.db"
)

# ─── PAGE CONFIG ───
st.set_page_config(
    page_title="SecureOne Admin Dashboard",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── CUSTOM CSS ───
st.markdown(
    """
<style>
  header {
    background: #003135 !important;
}

/* Keep toolbar visible so sidebar can be reopened */
[data-testid="stToolbar"] {
    visibility: visible !important;
}

/* Expand sidebar by default */
[data-testid="stSidebar"] {
    background: #024950 !important;
    border-right: 1px solid #0a6570 !important;
}

  /* Remove top padding */
  .block-container {
  padding-top: 1rem;
  }

  /* Set full dark background */
  .stApp {
   background-color: #003135;
  }
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Poppins:wght@600;700&display=swap');

  /* ── GLOBAL ── */
  html, body, .stApp {
    background-color: #003135 !important;
    font-family: 'Inter', sans-serif;
    color: #e2e8f0 !important;
  }
 .topbar {
  background-color: #003135;
  color: #ffffff;
  border-bottom: 1px solid #024950;
  }

  /* Force all text visible on dark bg */
  .stApp p, .stApp span, .stApp div, .stApp label,
  .stApp li, .stApp td, .stApp th {
    color: #e2e8f0 !important;
  }

  /* Streamlit default text overrides */
  [data-testid="stMarkdownContainer"] p,
  [data-testid="stMarkdownContainer"] li,
  [data-testid="stMarkdownContainer"] span {
    color: #e2e8f0 !important;
  }

  /* Tables inside dataframes */
  [data-testid="stDataFrame"] td,
  [data-testid="stDataFrame"] th,
  [data-testid="stDataFrame"] span {
    color: #e2e8f0 !important;
    background-color: #0d1117 !important;
  }

  /* Info / success / warning text */
  .stAlert p { color: #e2e8f0 !important; }

  /* Select box, input text */
  .stSelectbox label, .stTextInput label, .stNumberInput label {
    color: #cbd5e1 !important;
  }
.main .block-container {
    padding-top: 1rem;
    padding-right: 2rem;
    padding-bottom: 2rem;
    padding-left: 2rem;
    max-width: 100%;
}
  /* Hide Streamlit top white bar completely */
[data-testid="stHeader"] {
  background: #003135 !important;
}


/* Fix top spacing */
section.main > div {
    padding-top: 1rem !important;
}

  /* ── SIDEBAR ── */
  [data-testid="stSidebar"] {
    background: #024950 !important;
    border-right: 1px solid #0a6570 !important;
  }
  [data-testid="stSidebar"] * {
    color: #cbd5e1 !important;
  }
  [data-testid="stSidebar"] .stRadio > div {
    gap: 4px;
  }
  [data-testid="stSidebar"] .stRadio label {
    background: rgba(255,255,255,0.05);
    border-radius: 10px;
    padding: 10px 14px !important;
    font-size: 0.92rem !important;
    font-weight: 500;
    cursor: pointer;
    transition: background 0.2s;
    display: flex;
    align-items: center;
    gap: 8px;
    border: 1px solid rgba(255,255,255,0.07);
    width: 100%;
  }
  [data-testid="stSidebar"] .stRadio label:hover {
    background: rgba(15,164,175,0.25) !important;
  }
  [data-testid="stSidebar"] .stRadio [data-testid="stMarkdownContainer"] p {
    font-size: 0.92rem !important;
    color: #cbd5e1 !important;
  }

  /* ── METRIC CARDS ── */
  [data-testid="metric-container"] {
    background: #024950 !important;
    border: 1px solid #0a6570 !important;
    border-radius: 14px !important;
    padding: 1.2rem 1.4rem !important;
    box-shadow: 0 2px 8px rgba(0,0,0,0.3) !important;
  }
  [data-testid="metric-container"] [data-testid="stMetricValue"] {
    color: #AFDDE5 !important;
    font-family: 'Poppins', sans-serif !important;
    font-size: 2rem !important;
    font-weight: 700 !important;
  }
  [data-testid="metric-container"] [data-testid="stMetricLabel"] {
    color: #94a3b8 !important;
    font-size: 0.72rem !important;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    font-weight: 600;
  }
  /* metric delta */
  [data-testid="stMetricDelta"] { color: #94a3b8 !important; }

  /* ── HEADERS ── */
  h1 { color: #AFDDE5 !important; font-family: 'Poppins', sans-serif !important; font-size: 1.7rem !important; font-weight: 700 !important; }
  h2 { color: #f1f5f9 !important; font-size: 1.15rem !important; font-weight: 600 !important; }
  h3 { color: #e2e8f0 !important; font-size: 0.95rem !important; font-weight: 600 !important; }

  /* ── DIVIDERS ── */
  hr { border-color: #0a6570 !important; }

  /* ── DATAFRAME ── */
  [data-testid="stDataFrame"] {
    border-radius: 12px !important;
    border: 1px solid #0a6570 !important;
    overflow: hidden !important;
  }

  /* ── TABS ── */
  .stTabs [data-baseweb="tab-list"] {
    background: #024950;
    border-radius: 12px;
    padding: 4px;
    gap: 4px;
    border: 1px solid #0a6570;
  }
  .stTabs [data-baseweb="tab"] {
    color: #94a3b8 !important;
    border-radius: 8px !important;
    font-size: 0.88rem !important;
    font-weight: 500 !important;
  }
  .stTabs [data-baseweb="tab"][aria-selected="true"] {
    background: #0FA4AF !important;
    color: white !important;
  }

  /* ── HOME MODULE CARDS ── */
  .module-card {
    background: #024950;
    border: 1px solid #0a6570;
    border-radius: 16px;
    padding: 1.5rem;
    margin-bottom: 1.1rem;
    box-shadow: 0 2px 10px rgba(0,0,0,0.3);
    display: flex;
    align-items: flex-start;
    gap: 1.2rem;
    transition: box-shadow 0.2s;
  }
  .module-card:hover { box-shadow: 0 4px 20px rgba(15,164,175,0.2); }
  .module-icon {
    background: rgba(15,164,175,0.15);
    border-radius: 12px;
    width: 52px; height: 52px;
    display: flex; align-items: center; justify-content: center;
    font-size: 1.5rem; flex-shrink: 0;
  }
  .module-title { font-size: 1rem; font-weight: 600; color: #e2e8f0; margin-bottom: 4px; }
  .module-desc  { font-size: 0.83rem; color: #94a3b8; line-height: 1.5; margin-bottom: 10px; }
  .module-stat  { font-size: 1.6rem; font-weight: 700; color: #0FA4AF; font-family: 'Poppins', sans-serif; }
  .module-stat-label { font-size: 0.72rem; color: #64748b; text-transform: uppercase; letter-spacing: 0.06em; }
  .badge {
    display: inline-block;
    padding: 3px 10px;
    border-radius: 20px;
    font-size: 0.75rem;
    font-weight: 600;
  }
  .badge-blue   { background: rgba(15,164,175,0.2); color: #AFDDE5; }
  .badge-red    { background: rgba(150,71,52,0.25); color: #f87171; }
  .badge-green  { background: rgba(22,163,74,0.15); color: #4ade80; }
  .badge-amber  { background: rgba(245,158,11,0.15); color: #fbbf24; }

  /* ── TOP HEADER BAR ── */
  .top-header {
    width:100%;
    background: #024950;
    border-radius: 16px;
    padding: 1.2rem 1.6rem;
    margin-bottom: 1.5rem;
    display: flex;
    justify-content: space-between;
    align-items: center;
    border: 1px solid #0a6570;
    box-shadow: 0 2px 8px rgba(0,0,0,0.3);
  }

  /* ── SECTION HEADER ── */
  .section-header {
    display: flex;
    align-items: center;
    gap: 10px;
    margin-bottom: 1rem;
    padding-bottom: 0.6rem;
    border-bottom: 2px solid #0a6570;
  }
  .section-header-text { font-size: 1.05rem; font-weight: 700; color: #e2e8f0; }

  /* ── PROGRESS BAR ── */
  .progress-wrap { background: #0a6570; border-radius: 999px; height: 12px; width: 100%; margin: 8px 0; }
  .progress-fill { background: linear-gradient(90deg,#0FA4AF,#AFDDE5); border-radius: 999px; height: 12px; }

  /* ── CHART CARD ── */
  .chart-card {
    background: #024950;
    border: 1px solid #0a6570;
    border-radius: 14px;
    padding: 1.2rem;
    box-shadow: 0 2px 8px rgba(0,0,0,0.3);
    margin-bottom: 1rem;
  }
  .chart-title { font-size: 0.9rem; font-weight: 600; color: #cbd5e1; margin-bottom: 0.8rem; }

  /* ── BUTTON OVERRIDE ── */
  .stDownloadButton > button {
    background: #0FA4AF !important;
    color: white !important;
    border-radius: 10px !important;
    border: none !important;
    font-weight: 600 !important;
    font-size: 0.88rem !important;
    padding: 0.5rem 1.2rem !important;
  }
  .stDownloadButton > button:hover { background: #0b7a83 !important; }

  /* ── REFRESH BUTTON ── */
  .stButton > button {
    background: rgba(15,164,175,0.2) !important;
    color: #AFDDE5 !important;
    border: 1px solid #0FA4AF !important;
    border-radius: 10px !important;
    font-weight: 600 !important;
  }
  .stButton > button:hover { background: #0FA4AF !important; color: white !important; }

  /* Sidebar brand */
  .sidebar-brand {
    padding: 0.5rem 0 1.2rem;
    border-bottom: 1px solid rgba(255,255,255,0.1);
    margin-bottom: 1.2rem;
  }
  .sidebar-brand-title {
    font-family: 'Poppins', sans-serif;
    font-size: 1.3rem;
    font-weight: 700;
    color: white;
  }
  .sidebar-brand-sub {
    font-size: 0.73rem;
    color: rgba(255,255,255,0.45);
    text-transform: uppercase;
    letter-spacing: 0.1em;
    margin-top: 2px;
  }

  /* Info/success/warning boxes */
  .stAlert {
    background: #024950 !important;
    border-color: #0a6570 !important;
    color: #e2e8f0 !important;
  }
</style>
""",
    unsafe_allow_html=True,
)

# ─── MATPLOTLIB STYLE ───
plt.rcParams.update(
    {
        "figure.facecolor": "#024950",
        "axes.facecolor": "#003135",
        "axes.edgecolor": "#0a6570",
        "axes.labelcolor": "#94a3b8",
        "text.color": "#cbd5e1",
        "xtick.color": "#64748b",
        "ytick.color": "#64748b",
        "grid.color": "#0a6570",
        "grid.alpha": 0.6,
        "font.family": "DejaVu Sans",
        "axes.spines.top": False,
        "axes.spines.right": False,
    }
)

BLUE = "#0FA4AF"
LBLUE = "#AFDDE5"
TEAL = "#c97a5c"
RED = "#964734"
AMBER = "#f59e0b"
GREEN = "#16a34a"
PURPLE = "#AFDDE5"


# ─── DB HELPERS ───
def query(sql, params=()):
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        df = pd.read_sql_query(sql, conn, params=params)
        conn.close()
        return df
    except Exception as e:
        return pd.DataFrame()


def scalar(sql, params=()):
    try:
        conn = sqlite3.connect(DB_PATH)
        result = conn.execute(sql, params).fetchone()
        conn.close()
        return result[0] if result else 0
    except:
        return 0


# ─── EXCEL EXPORT HELPER ───
def build_excel(sheets: dict) -> bytes:
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        written = 0
        for name, df in sheets.items():
            if df is not None and not df.empty:
                df.to_excel(writer, sheet_name=name[:31], index=False)
                ws = writer.sheets[name[:31]]
                thin = Side(style="thin", color="0e4a7a")
                border = Border(left=thin, right=thin, top=thin, bottom=thin)
                for cell in ws[1]:
                    cell.font = Font(bold=True, color="FFFFFF", name="Arial", size=10)
                    cell.fill = PatternFill("solid", start_color="813772")
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                    cell.border = border
                for row in ws.iter_rows(min_row=2):
                    for cell in row:
                        cell.font = Font(name="Arial", size=9)
                        cell.border = border
                        cell.alignment = Alignment(vertical="center")
                for col in ws.columns:
                    max_len = max(
                        (len(str(c.value)) for c in col if c.value), default=10
                    )
                    ws.column_dimensions[col[0].column_letter].width = min(
                        max_len + 4, 40
                    )
                written += 1
        if written == 0:
            placeholder = pd.DataFrame(
                [
                    {
                        "Info": "No data available yet. Register entries to see records here."
                    }
                ]
            )
            placeholder.to_excel(writer, sheet_name="No Data", index=False)
    return buf.getvalue()


# ─── SIDEBAR ───
with st.sidebar:
    st.markdown(
        """
    <div class="sidebar-brand">
      <div style="font-size:1.8rem;margin-bottom:4px;">🛡️</div>
      <div class="sidebar-brand-title">SecureOne</div>
      <div class="sidebar-brand-sub">Admin Dashboard</div>
    </div>
    """,
        unsafe_allow_html=True,
    )

    module = st.radio(
        "Navigate",
        [
            "🏠  Overview",
            "🏥  Hospital",
            "🌾  PDS",
            "🏘️  HomeGuard",
            "✈️  Airport",
        ],
        label_visibility="collapsed",
    )

    st.markdown(
        "<div style='margin-top:auto;padding-top:2rem;border-top:1px solid rgba(255,255,255,0.1);margin-top:2rem;'></div>",
        unsafe_allow_html=True,
    )
    if st.button("🔄 Refresh", use_container_width=True):
        st.rerun()
    st.markdown(
        f"<p style='font-size:0.7rem;color:rgba(255,255,255,0.3);margin-top:8px;text-align:center;'>DB: {os.path.basename(DB_PATH)}</p>",
        unsafe_allow_html=True,
    )


# ═══════════════════════════════════════════
# 🏠 OVERVIEW  ← this is the `if`, must come first
# ═══════════════════════════════════════════
if "Overview" in module:
    st.markdown(
        """
    <div class="top-header">
      <div>
        <div style="font-size:1.4rem;font-weight:700;color:#AFDDE5;font-family:'Poppins',sans-serif;">🛡️ SecureOne — Overview</div>
        <div style="font-size:0.82rem;color:#94a3b8;">All modules at a glance</div>
      </div>
    </div>
    """,
        unsafe_allow_html=True,
    )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.metric("🏥 Patients", scalar("SELECT COUNT(*) FROM hospital_registry"))
    with c2:
        st.metric("🌾 Beneficiaries", scalar("SELECT COUNT(*) FROM pds_registry"))
    with c3:
        st.metric("🏘️ Residents", scalar("SELECT COUNT(*) FROM home_registry"))
    with c4:
        st.metric("✈️ Passengers", scalar("SELECT COUNT(*) FROM airport_registry"))

    st.divider()

    c5, c6, c7, c8 = st.columns(4)
    with c5:
        st.metric(
            "🚨 Hospital Fraud",
            scalar("SELECT COUNT(*) FROM hospital_fraud_logs"),
            delta_color="inverse",
        )
    with c6:
        st.metric(
            "🚨 PDS Duplicates",
            scalar("SELECT COUNT(*) FROM pds_fraud_logs"),
            delta_color="inverse",
        )
    with c7:
        st.metric(
            "🚨 Home Alerts",
            scalar("SELECT COUNT(*) FROM home_fraud_logs"),
            delta_color="inverse",
        )
    with c8:
        st.metric(
            "🚨 Airport Alerts",
            scalar("SELECT COUNT(*) FROM airport_fraud_logs"),
            delta_color="inverse",
        )

    st.info(
        "Use the sidebar to navigate into each module for detailed records and reports."
    )


# ═══════════════════════════════════════════
# 🏥 HOSPITAL
# ═══════════════════════════════════════════
elif "Hospital" in module:
    st.markdown(
        """
    <div class="top-header">
      <div>
        <div style="font-size:1.4rem;font-weight:700;color:#AFDDE5;font-family:'Poppins',sans-serif;">🏥 Hospital / HealthSecure</div>
        <div style="font-size:0.82rem;color:#94a3b8;">Patient Identity & Insurance Fraud Prevention</div>
      </div>
    </div>
    """,
        unsafe_allow_html=True,
    )

    c1, c2, c3 = st.columns(3)
    with c1:
        st.metric("Total Patients", scalar("SELECT COUNT(*) FROM hospital_registry"))
    with c2:
        st.metric("Medical Records", scalar("SELECT COUNT(*) FROM hospital_records"))
    with c3:
        st.metric(
            "🚨 Fraud Alerts",
            scalar("SELECT COUNT(*) FROM hospital_fraud_logs"),
            delta_color="inverse",
        )

    st.divider()
    tab1, tab2 = st.tabs(["📋 Patient Registry", "🚨 Fraud Log"])
    with tab1:
        df = query(
            "SELECT aadhaar, name, blood_group, phone, insurance_id, fingerprint_status, registered_at FROM hospital_registry ORDER BY registered_at DESC LIMIT 200"
        )
        if not df.empty:
            st.dataframe(df, use_container_width=True, hide_index=True)
        else:
            st.info("No patients registered yet.")
    with tab2:
        fdf = query(
            "SELECT aadhaar, fraud_type, details, timestamp FROM hospital_fraud_logs ORDER BY timestamp DESC LIMIT 200"
        )
        if not fdf.empty:
            st.dataframe(fdf, use_container_width=True, hide_index=True)
        else:
            st.success("✅ No fraud attempts recorded.")

    st.divider()
    h_voter = query("SELECT * FROM hospital_registry ORDER BY registered_at DESC")
    h_fraud = query("SELECT * FROM hospital_fraud_logs ORDER BY timestamp DESC")
    excel_bytes = build_excel({"Patient Registry": h_voter, "Fraud Log": h_fraud})
    st.download_button(
        "⬇️  Download Hospital Report (Excel)",
        excel_bytes,
        f"hospital_report_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


# ═══════════════════════════════════════════
# 🌾 PDS
# ═══════════════════════════════════════════
elif "PDS" in module:
    st.markdown(
        """
    <div class="top-header">
      <div>
        <div style="font-size:1.4rem;font-weight:700;color:#AFDDE5;font-family:'Poppins',sans-serif;">🌾 PDS / PublicSecure</div>
        <div style="font-size:0.82rem;color:#94a3b8;">Public Distribution System — Beneficiary Authentication</div>
      </div>
    </div>
    """,
        unsafe_allow_html=True,
    )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.metric("Beneficiaries", scalar("SELECT COUNT(*) FROM pds_registry"))
    with c2:
        st.metric("Distributions", scalar("SELECT COUNT(*) FROM pds_transactions"))
    with c3:
        st.metric(
            "BPL Families",
            scalar("SELECT COUNT(*) FROM pds_registry WHERE category='BPL'"),
        )
    with c4:
        st.metric(
            "🚨 Duplicates",
            scalar("SELECT COUNT(*) FROM pds_fraud_logs"),
            delta_color="inverse",
        )

    st.divider()
    col1, col2 = st.columns(2)
    with col1:
        cat_df = query(
            "SELECT category, COUNT(*) as count FROM pds_registry GROUP BY category"
        )
        if not cat_df.empty:
            st.markdown(
                '<div class="chart-card"><div class="chart-title">Beneficiaries by Category</div>',
                unsafe_allow_html=True,
            )
            fig, ax = plt.subplots(figsize=(5, 3.5))
            colors_pie = [BLUE, TEAL, AMBER]
            wedge_props = dict(width=0.45, edgecolor="#003135", linewidth=2)
            ax.pie(
                cat_df["count"],
                labels=cat_df["category"],
                colors=colors_pie[: len(cat_df)],
                wedgeprops=wedge_props,
                autopct="%1.0f%%",
                pctdistance=0.72,
                textprops={"color": "#cbd5e1", "fontsize": 9},
            )
            ax.set_aspect("equal")
            plt.tight_layout()
            st.pyplot(fig, use_container_width=True)
            st.markdown("</div>", unsafe_allow_html=True)
    with col2:
        df = query(
            "SELECT aadhaar, name, location, category, family_size FROM pds_registry ORDER BY registered_at DESC LIMIT 20"
        )
        if not df.empty:
            st.dataframe(df, use_container_width=True, hide_index=True)

    st.divider()
    p_reg = query("SELECT * FROM pds_registry ORDER BY registered_at DESC")
    p_fraud = query("SELECT * FROM pds_fraud_logs ORDER BY timestamp DESC")
    p_tx = query("SELECT * FROM pds_transactions ORDER BY timestamp DESC")
    excel_bytes = build_excel(
        {"Beneficiaries": p_reg, "Transactions": p_tx, "Fraud Log": p_fraud}
    )
    st.download_button(
        "⬇️  Download PDS Report (Excel)",
        excel_bytes,
        f"pds_report_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


# ═══════════════════════════════════════════
# 🏠 HOMEGUARD
# ═══════════════════════════════════════════
elif "HomeGuard" in module or "Home" in module:
    st.markdown(
        """
    <div class="top-header">
      <div>
        <div style="font-size:1.4rem;font-weight:700;color:#AFDDE5;font-family:'Poppins',sans-serif;">🏠 HomeGuard Security</div>
        <div style="font-size:0.82rem;color:#94a3b8;">Residential Biometric Access Control System</div>
      </div>
    </div>
    """,
        unsafe_allow_html=True,
    )

    c1, c2, c3 = st.columns(3)
    with c1:
        st.metric("Residents", scalar("SELECT COUNT(*) FROM home_registry"))
    with c2:
        st.metric("Entry Logs", scalar("SELECT COUNT(*) FROM home_entries"))
    with c3:
        st.metric(
            "🚨 Unauthorized",
            scalar("SELECT COUNT(*) FROM home_fraud_logs"),
            delta_color="inverse",
        )

    st.divider()
    tab1, tab2 = st.tabs(["👥 Residents", "🚨 Alerts"])
    with tab1:
        df = query(
            "SELECT name, flat_number, phone, fingerprint_id, fingerprint_status FROM home_registry ORDER BY registered_at DESC LIMIT 200"
        )
        if not df.empty:
            st.dataframe(df, use_container_width=True, hide_index=True)
        else:
            st.info("No residents registered yet.")
    with tab2:
        fdf = query("SELECT * FROM home_fraud_logs ORDER BY timestamp DESC LIMIT 200")
        if not fdf.empty:
            st.dataframe(fdf, use_container_width=True, hide_index=True)
        else:
            st.success("✅ No unauthorized attempts.")

    st.divider()
    hg_reg = query("SELECT * FROM home_registry ORDER BY registered_at DESC")
    hg_fraud = query("SELECT * FROM home_fraud_logs ORDER BY timestamp DESC")
    hg_entry = query("SELECT * FROM home_entries ORDER BY timestamp DESC LIMIT 500")
    excel_bytes = build_excel(
        {"Residents": hg_reg, "Entry Logs": hg_entry, "Alerts": hg_fraud}
    )
    st.download_button(
        "⬇️  Download HomeGuard Report (Excel)",
        excel_bytes,
        f"homeguard_report_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


# ═══════════════════════════════════════════
# ✈️ AIRPORT
# ═══════════════════════════════════════════
elif "Airport" in module:
    st.markdown(
        """
    <div class="top-header">
      <div>
        <div style="font-size:1.4rem;font-weight:700;color:#AFDDE5;font-family:'Poppins',sans-serif;">✈️ Airport / AirSecure</div>
        <div style="font-size:0.82rem;color:#94a3b8;">Passenger Identity Verification & Blacklist Screening</div>
      </div>
    </div>
    """,
        unsafe_allow_html=True,
    )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.metric("Passengers", scalar("SELECT COUNT(*) FROM airport_registry"))
    with c2:
        st.metric(
            "Cleared",
            scalar("SELECT COUNT(*) FROM airport_logs WHERE status='CLEARED'"),
        )
    with c3:
        st.metric(
            "Blacklisted",
            scalar("SELECT COUNT(*) FROM airport_registry WHERE is_blacklisted=1"),
        )
    with c4:
        st.metric(
            "🚨 Alerts",
            scalar("SELECT COUNT(*) FROM airport_fraud_logs"),
            delta_color="inverse",
        )

    st.divider()
    tab1, tab2, tab3 = st.tabs(
        ["🧳 Passenger Registry", "✈️ Flight Logs", "🚨 Security Alerts"]
    )
    with tab1:
        df = query(
            "SELECT aadhaar, name, passport_no, nationality, is_blacklisted, fingerprint_status FROM airport_registry ORDER BY registered_at DESC LIMIT 200"
        )
        if not df.empty:
            df["is_blacklisted"] = df["is_blacklisted"].map(
                {0: "✅ Clear", 1: "🚨 BLACKLISTED"}
            )
            st.dataframe(df, use_container_width=True, hide_index=True)
        else:
            st.info("No passengers registered yet.")
    with tab2:
        log_df = query(
            "SELECT aadhaar, flight_no, ticket_id, status, timestamp FROM airport_logs ORDER BY timestamp DESC LIMIT 200"
        )
        if not log_df.empty:
            st.dataframe(log_df, use_container_width=True, hide_index=True)
        else:
            st.info("No flight logs yet.")
    with tab3:
        alert_df = query(
            "SELECT aadhaar, fraud_type, details, timestamp FROM airport_fraud_logs ORDER BY timestamp DESC LIMIT 200"
        )
        if not alert_df.empty:
            st.dataframe(alert_df, use_container_width=True, hide_index=True)
        else:
            st.success("✅ No security alerts recorded.")

    st.divider()
    a_reg = query("SELECT * FROM airport_registry ORDER BY registered_at DESC")
    a_fraud = query("SELECT * FROM airport_fraud_logs ORDER BY timestamp DESC")
    a_logs = query("SELECT * FROM airport_logs ORDER BY timestamp DESC LIMIT 500")
    excel_bytes = build_excel(
        {"Passengers": a_reg, "Flight Logs": a_logs, "Security Alerts": a_fraud}
    )
    st.download_button(
        "⬇️  Download Airport Report (Excel)",
        excel_bytes,
        f"airport_report_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
