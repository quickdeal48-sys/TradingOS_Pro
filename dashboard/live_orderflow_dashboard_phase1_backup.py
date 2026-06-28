# -*- coding: utf-8 -*-

import time
import pandas as pd
import psycopg2
import streamlit as st

DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 5433,
    "database": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}

SCHEMA = "trading_os_pro"
MAPPING_FILE = "/mnt/e/Trading/Config/nse_cash_equity_only.csv"

st.set_page_config(
    page_title="TradingOS Live Orderflow Dashboard",
    layout="wide",
)


# =========================
# DB
# =========================
def get_conn():
    return psycopg2.connect(**DB_CONFIG)


def read_sql(q):
    conn = get_conn()
    try:
        df = pd.read_sql(q, conn)
    finally:
        conn.close()
    return df


# =========================
# SYMBOL MAPPING
# =========================
@st.cache_data
def load_symbol_mapping():
    df = pd.read_csv(MAPPING_FILE)
    df = df[["instrument_key", "trading_symbol"]].drop_duplicates()

    return dict(zip(df["instrument_key"], df["trading_symbol"]))


SYMBOL_MAP = load_symbol_mapping()


def map_symbol(instrument_key):
    if pd.isna(instrument_key):
        return ""

    key = str(instrument_key)

    if key in SYMBOL_MAP:
        return SYMBOL_MAP[key]

    return key  # fallback


def add_symbol_columns(df):
    if df is None or df.empty:
        return df

    if "instrument_key" in df.columns:
        df = df.copy()
        df["symbol"] = df["instrument_key"].apply(map_symbol)

    return df


# =========================
# DATA LOADERS
# =========================
def load_fusion():
    df = read_sql(f"""
        SELECT *
        FROM {SCHEMA}.orderflow_fusion_signals
        ORDER BY ABS(final_score) DESC
    """)
    return add_symbol_columns(df)


def load_depth(instrument_key):
    safe_key = str(instrument_key).replace("'", "''")

    df = read_sql(f"""
        SELECT *
        FROM {SCHEMA}.orderbook_depth_30
        WHERE instrument_key = '{safe_key}'
        LIMIT 1
    """)

    return add_symbol_columns(df)


def load_absorption():
    df = read_sql(f"""
        SELECT *
        FROM {SCHEMA}.absorption_signals_depth30
        ORDER BY score DESC
    """)
    return add_symbol_columns(df)


def load_spoof():
    df = read_sql(f"""
        SELECT *
        FROM {SCHEMA}.spoof_signals_depth30
        ORDER BY score DESC
    """)
    return add_symbol_columns(df)


def load_stacked():
    df = read_sql(f"""
        SELECT *
        FROM {SCHEMA}.stacked_liquidity_signals_depth30
        ORDER BY score DESC
    """)
    return add_symbol_columns(df)


# =========================
# DEPTH LADDER
# =========================
def build_ladder(row):
    rows = []

    for i in range(1, 31):
        rows.append({
            "Level": i,
            "Bid Qty": row.get(f"bid_q{i}", 0),
            "Bid Price": row.get(f"bid_p{i}", 0),
            "Ask Price": row.get(f"ask_p{i}", 0),
            "Ask Qty": row.get(f"ask_q{i}", 0),
        })

    return pd.DataFrame(rows)


# =========================
# UI
# =========================
st.title("📊 TradingOS Live Orderflow Dashboard — Upstox Depth30")

refresh = st.sidebar.slider("Refresh seconds", 1, 10, 2)
auto = st.sidebar.checkbox("Auto refresh", value=True)

fusion = load_fusion()

if fusion.empty:
    st.warning("No fusion signals yet.")

else:
    c1, c2, c3, c4 = st.columns(4)

    with c1:
        st.metric("Tracked Symbols", len(fusion))

    with c2:
        st.metric(
            "Strong Long",
            int((fusion["bias"] == "STRONG_LONG").sum())
        )

    with c3:
        st.metric(
            "Strong Short",
            int((fusion["bias"] == "STRONG_SHORT").sum())
        )

    with c4:
        st.metric(
            "Max Confidence",
            round(float(fusion["confidence"].max()), 2)
        )

    st.subheader("🔥 Fusion Signals")

    st.dataframe(
        fusion[[
            "symbol",
            "instrument_key",
            "ltp",
            "final_score",
            "confidence",
            "bias",
            "reason",
            "updated_at",
        ]],
        use_container_width=True,
        height=320,
    )

    # CLEAN SYMBOL DROPDOWN
    symbol_to_key = dict(zip(fusion["symbol"], fusion["instrument_key"]))

    selected_symbol = st.selectbox(
        "Select symbol for Depth30 ladder",
        fusion["symbol"].tolist()
    )

    selected_key = symbol_to_key[selected_symbol]

    depth = load_depth(selected_key)

    if not depth.empty:
        row = depth.iloc[0]
        ladder = build_ladder(row)

        st.subheader(f"📘 Depth30 Ladder — {selected_symbol}")

        d1, d2, d3, d4 = st.columns(4)

        with d1:
            st.metric("Symbol", selected_symbol)

        with d2:
            st.metric("LTP", row.get("ltp", 0))

        with d3:
            st.metric("TBQ", int(row.get("tbq", 0) or 0))

        with d4:
            st.metric("TSQ", int(row.get("tsq", 0) or 0))

        st.caption(f"Instrument Key: {selected_key}")
        st.caption(f"Updated: {row.get('updated_at', '')}")

        st.dataframe(
            ladder,
            use_container_width=True,
            height=700,
        )

# =========================
# SIGNAL TABLES
# =========================
st.subheader("🧲 Absorption Signals")
abs_df = load_absorption()
st.dataframe(abs_df, use_container_width=True, height=260)

st.subheader("🎭 Spoof Signals")
spoof_df = load_spoof()
st.dataframe(spoof_df, use_container_width=True, height=260)

st.subheader("🧱 Stacked Liquidity")
stacked_df = load_stacked()
st.dataframe(stacked_df, use_container_width=True, height=260)

# =========================
# AUTO REFRESH
# =========================
if auto:
    time.sleep(refresh)
    st.rerun()
