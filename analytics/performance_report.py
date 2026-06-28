import pandas as pd
from core.db import get_connection


def fetch_exits(conn):
    return pd.read_sql("""
        SELECT *
        FROM trading_os_pro.trade_exits
        ORDER BY ts
    """, conn)


def fetch_positions(conn):
    return pd.read_sql("""
        SELECT *
        FROM trading_os_pro.positions
    """, conn)


def fetch_orders(conn):
    return pd.read_sql("""
        SELECT *
        FROM trading_os_pro.orders
        ORDER BY ts DESC
        LIMIT 50
    """, conn)


def main():
    print("📊 TradingOS Pro Performance Report")

    conn = get_connection()

    exits = fetch_exits(conn)
    positions = fetch_positions(conn)
    orders = fetch_orders(conn)

    print("\n==============================")
    print("OPEN POSITIONS")
    print("==============================")
    print(positions if not positions.empty else "No open positions")

    print("\n==============================")
    print("RECENT ORDERS")
    print("==============================")
    print(orders if not orders.empty else "No orders found")

    print("\n==============================")
    print("CLOSED TRADE PERFORMANCE")
    print("==============================")

    if exits.empty:
        print("No closed trades yet")
        conn.close()
        return

    total_trades = len(exits)
    wins = len(exits[exits["pnl"] > 0])
    losses = len(exits[exits["pnl"] <= 0])
    win_rate = (wins / total_trades) * 100 if total_trades else 0

    total_pnl = exits["pnl"].sum()
    avg_pnl = exits["pnl"].mean()
    best_trade = exits["pnl"].max()
    worst_trade = exits["pnl"].min()

    exits["cum_pnl"] = exits["pnl"].cumsum()
    max_drawdown = (exits["cum_pnl"].cummax() - exits["cum_pnl"]).max()

    print(f"Total trades : {total_trades}")
    print(f"Wins         : {wins}")
    print(f"Losses       : {losses}")
    print(f"Win rate     : {win_rate:.2f}%")
    print(f"Total P&L    : ₹{total_pnl:.2f}")
    print(f"Average P&L  : ₹{avg_pnl:.2f}")
    print(f"Best trade   : ₹{best_trade:.2f}")
    print(f"Worst trade  : ₹{worst_trade:.2f}")
    print(f"Max drawdown : ₹{max_drawdown:.2f}")

    print("\n==============================")
    print("EXIT REASONS")
    print("==============================")
    print(exits["exit_reason"].value_counts())

    conn.close()


if __name__ == "__main__":
    main()
