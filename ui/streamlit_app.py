import sys
import os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import pandas as pd
import streamlit as st
from core.db import get_connection


st.set_page_config(page_title="TradingOS Pro Dashboard", layout="wide")

st.title("📊 TradingOS Pro Dashboard")


@st.cache_data(ttl=5)
def load_data():
    conn = get_connection()

    positions = pd.read_sql("SELECT * FROM trading_os_pro.positions", conn)
    orders = pd.read_sql("""
        SELECT *
        FROM trading_os_pro.orders
        ORDER BY ts DESC
        LIMIT 100
    """, conn)
    exits = pd.read_sql("""
        SELECT *
        FROM trading_os_pro.trade_exits
        ORDER BY ts DESC
        LIMIT 200
    """, conn)
    signals = pd.read_sql("""
        SELECT *
        FROM trading_os_pro.signal_scores
        ORDER BY rank
    """, conn)

    conn.close()
    return positions, orders, exits, signals


positions, orders, exits, signals = load_data()

col1, col2, col3, col4 = st.columns(4)

total_pnl = exits["pnl"].sum() if not exits.empty else 0
closed_trades = len(exits)
open_positions = len(positions)
win_rate = (
    len(exits[exits["pnl"] > 0]) / closed_trades * 100
    if closed_trades > 0 else 0
)

col1.metric("Open Positions", open_positions)
col2.metric("Closed Trades", closed_trades)
col3.metric("Total P&L", f"₹{total_pnl:.2f}")
col4.metric("Win Rate", f"{win_rate:.2f}%")

st.subheader("📌 Ranked Signals")
st.dataframe(signals, use_container_width=True)

st.subheader("📂 Open Positions")
st.dataframe(positions, use_container_width=True)

st.subheader("🧾 Recent Orders")
st.dataframe(orders, use_container_width=True)

st.subheader("🔴 Closed Trades")
st.dataframe(exits, use_container_width=True)

if not exits.empty:
    exits_sorted = exits.sort_values("ts")
    exits_sorted["cum_pnl"] = exits_sorted["pnl"].cumsum()

    st.subheader("📈 Cumulative P&L")
    st.line_chart(exits_sorted.set_index("ts")["cum_pnl"])

    st.subheader("📊 Exit Reason Breakdown")
    st.bar_chart(exits["exit_reason"].value_counts())
