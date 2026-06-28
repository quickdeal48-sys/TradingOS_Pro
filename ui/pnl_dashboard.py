import streamlit as st
import pandas as pd
import plotly.express as px
from core.db import get_connection

st.set_page_config(layout="wide", page_title="TradingOS Pro Dashboard")

st.title("📊 TradingOS Pro — Live Dashboard")

conn = get_connection()

# =========================
# 1. REALIZED P&L
# =========================
df_perf = pd.read_sql("""
    SELECT
        SUM(pnl) AS total_pnl,
        COUNT(*) AS trades,
        AVG(pnl) AS avg_pnl
    FROM trading_os_pro.trade_outcomes
""", conn)

total_pnl = df_perf.iloc[0]["total_pnl"] or 0
total_trades = df_perf.iloc[0]["trades"] or 0
avg_pnl = df_perf.iloc[0]["avg_pnl"] or 0

# =========================
# 2. OPEN POSITIONS (LIVE MTM)
# =========================
df_pos = pd.read_sql("""
    SELECT
        p.instrument_key,
        p.side,
        p.qty,
        p.avg_price,
        q.ltp
    FROM trading_os_pro.positions p
    LEFT JOIN trading_os_pro.dhan_quote_state q
      ON p.instrument_key = q.instrument_key
""", conn)

if not df_pos.empty:
    df_pos["ltp"] = df_pos["ltp"].astype(float)
    df_pos["avg_price"] = df_pos["avg_price"].astype(float)
    df_pos["qty"] = df_pos["qty"].astype(float)

    df_pos["mtm"] = df_pos.apply(
        lambda x: (x["ltp"] - x["avg_price"]) * x["qty"]
        if x["side"] == "LONG"
        else (x["avg_price"] - x["ltp"]) * x["qty"],
        axis=1,
    )

    df_pos["capital"] = df_pos["qty"] * df_pos["avg_price"]

    live_mtm = df_pos["mtm"].sum()
    capital_used = df_pos["capital"].sum()
else:
    live_mtm = 0
    capital_used = 0

# =========================
# 3. METRICS PANEL
# =========================
col1, col2, col3, col4 = st.columns(4)

col1.metric("💰 Total P&L", f"{total_pnl:,.0f}")
col2.metric("📈 Live MTM", f"{live_mtm:,.0f}")
col3.metric("💼 Capital Used", f"{capital_used:,.0f}")
col4.metric("🔢 Trades", int(total_trades))

# =========================
# 4. EQUITY CURVE
# =========================
df_curve = pd.read_sql("""
    SELECT created_at, pnl
    FROM trading_os_pro.trade_outcomes
    ORDER BY created_at
""", conn)

if not df_curve.empty:
    df_curve["cum_pnl"] = df_curve["pnl"].cumsum()

    fig = px.line(df_curve, x="created_at", y="cum_pnl",
                  title="📈 Equity Curve")

    st.plotly_chart(fig, use_container_width=True)

# =========================
# 5. OPEN POSITIONS TABLE
# =========================
st.subheader("📌 Open Positions")

if not df_pos.empty:
    st.dataframe(
        df_pos.sort_values("mtm", ascending=False),
        use_container_width=True
    )
else:
    st.info("No open positions")

# =========================
# 6. TOP / WORST TRADES
# =========================
col1, col2 = st.columns(2)

df_top = pd.read_sql("""
    SELECT instrument_key, pnl
    FROM trading_os_pro.trade_outcomes
    ORDER BY pnl DESC
    LIMIT 10
""", conn)

df_bottom = pd.read_sql("""
    SELECT instrument_key, pnl
    FROM trading_os_pro.trade_outcomes
    ORDER BY pnl ASC
    LIMIT 10
""", conn)

with col1:
    st.subheader("🏆 Top Trades")
    st.dataframe(df_top, use_container_width=True)

with col2:
    st.subheader("🔻 Worst Trades")
    st.dataframe(df_bottom, use_container_width=True)

conn.close()
