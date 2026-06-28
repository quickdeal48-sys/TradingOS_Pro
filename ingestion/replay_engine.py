import time
import pandas as pd
from core.db import get_connection

REPLAY_SPEED = 0.1


def already_has_data(conn):
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM trading_os_pro.ohlc_1m_replay;")
    count = cur.fetchone()[0]
    return count > 0


def main():
    print("🎬 Replay engine check...")

    conn = get_connection()

    if already_has_data(conn):
        print("✅ Replay already populated — skipping")
        conn.close()
        return

    print("📥 Loading historical data...")

    df = pd.read_sql("""
        SELECT *
        FROM trading_os_pro.ohlc_1m
        ORDER BY ts
    """, conn)

    print(f"Loaded {len(df)} rows")

    timestamps = sorted(df["ts"].unique())

    cur = conn.cursor()

    for ts in timestamps:
        batch = df[df["ts"] == ts]

        for _, row in batch.iterrows():
            cur.execute("""
                INSERT INTO trading_os_pro.ohlc_1m_replay
                (instrument_key, ts, open, high, low, close, volume)
                VALUES (%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT DO NOTHING
            """, (
                row["instrument_key"],
                row["ts"],
                row["open"],
                row["high"],
                row["low"],
                row["close"],
                row["volume"]
            ))

        conn.commit()

        print(f"⏱ Replayed: {ts}")

        time.sleep(REPLAY_SPEED)

    conn.close()
    print("✅ Replay complete")


if __name__ == "__main__":
    main()
