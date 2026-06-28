# -*- coding: utf-8 -*-

import os
import json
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
WATCHLIST_FILE = "/mnt/e/Trading/TradingOS_Pro/dashboard/active_watchlist.json"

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
# SYMBOL MAP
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
    return SYMBOL_MAP.get(key, key)

def reverse_map(symbol):
    for k, v in SYMBOL_MAP.items():
        if v == symbol:
            return k
    return None

def add_symbol_columns(df):
    if df is None or df.empty:
        return df
    if "instrument_key" in df.columns:
        df = df.copy()
        df["symbol"] = df["instrument_key"].apply(map_symbol)
    return df

# =========================
# WATCHLIST STATE
# =========================
DEFAULT_STATE = {
    "auto_mode": True,
    "max_depth_symbols": 10,
    "locked_symbols": [],
    "manual_symbols": [],
}

def load_watchlist():
    if not os.path.exists(WATCHLIST_FILE):
        save_watchlist(DEFAULT_STATE)
        return DEFAULT_STATE.copy()

    with open(WATCHLIST_FILE, "r") as f:
        return json.load(f)

def save_watchlist(state):
    with open(WATCHLIST_FILE, "w") as f:
        json.dump(state, f, indent=2)

watch_state = load_watchlist()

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

auto_refresh = st.sidebar.checkbox("Auto refresh", value=True)

st.sidebar.markdown("---")
st.sidebar.subheader("⚙️ Active Watchlist Control")

auto_mode = st.sidebar.checkbox(
    "AUTO DEPTH SELECTION",
    value=watch_state["auto_mode"]
)

max_depth = st.sidebar.slider(
    "Max active D30 symbols",
    5,
    15,
    watch_state["max_depth_symbols"]
)

all_symbols = sorted(list(set(SYMBOL_MAP.values())))

selected_add = st.sidebar.selectbox(
    "Add manual symbol",
    [""] + all_symbols
)

if st.sidebar.button("➕ Add Symbol"):
    if selected_add and selected_add not in watch_state["manual_symbols"]:
        watch_state["manual_symbols"].append(selected_add)

selected_lock = st.sidebar.selectbox(
    "Lock symbol",
    [""] + all_symbols
)

if st.sidebar.button("🔒 Lock Symbol"):
    if selected_lock and selected_lock not in watch_state["locked_symbols"]:
        watch_state["locked_symbols"].append(selected_lock)

if watch_state["manual_symbols"]:
    remove_manual = st.sidebar.selectbox(
        "Remove manual symbol",
        [""] + watch_state["manual_symbols"]
    )

    if st.sidebar.button("❌ Remove Manual"):
        if remove_manual in watch_state["manual_symbols"]:
            watch_state["manual_symbols"].remove(remove_manual)

if watch_state["locked_symbols"]:
    remove_lock = st.sidebar.selectbox(
        "Unlock symbol",
        [""] + watch_state["locked_symbols"]
    )

    if st.sidebar.button("🔓 Unlock"):
        if remove_lock in watch_state["locked_symbols"]:
            watch_state["locked_symbols"].remove(remove_lock)

watch_state["auto_mode"] = auto_mode
watch_state["max_depth_symbols"] = max_depth

save_watchlist(watch_state)

st.sidebar.markdown("---")
st.sidebar.write("Manual Symbols:")
st.sidebar.write(watch_state["manual_symbols"])

st.sidebar.write("Locked Symbols:")
st.sidebar.write(watch_state["locked_symbols"])

fusion = load_fusion()

if fusion.empty:
    st.warning("No fusion signals yet")

else:
    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Tracked Symbols", len(fusion))
    c2.metric("Strong Long", int((fusion["bias"] == "STRONG_LONG").sum()))
    c3.metric("Strong Short", int((fusion["bias"] == "STRONG_SHORT").sum()))
    c4.metric("Max Confidence", round(float(fusion["confidence"].max()), 2))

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

        d1.metric("Symbol", selected_symbol)
        d2.metric("LTP", row.get("ltp", 0))
        d3.metric("TBQ", int(row.get("tbq", 0) or 0))
        d4.metric("TSQ", int(row.get("tsq", 0) or 0))

        st.caption(f"Instrument Key: {selected_key}")
        st.caption(f"Updated: {row.get('updated_at', '')}")

        st.dataframe(
            ladder,
            use_container_width=True,
            height=700,
        )

st.subheader("🧲 Absorption Signals")
st.dataframe(load_absorption(), use_container_width=True, height=260)

st.subheader("🎭 Spoof Signals")
st.dataframe(load_spoof(), use_container_width=True, height=260)

st.subheader("🧱 Stacked Liquidity")
st.dataframe(load_stacked(), use_container_width=True, height=260)

if auto_refresh:
    time.sleep(refresh)
    st.rerun()
