import psycopg2
import time

DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 5433,
    "database": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}

conn = psycopg2.connect(**DB_CONFIG)
cur = conn.cursor()

print("🚀 SIGNAL ENGINE STARTED")

last_processed_ts = None
first_run = True

while True:
    try:
        # 🔥 FIRST RUN → process last 5 minutes
        if first_run:
            cur.execute("""
                SELECT instrument_key, ts, open, high, low, close, volume
                FROM trading_os_pro.ohlc_1m
                WHERE ts >= NOW() - INTERVAL '5 minutes'
                ORDER BY ts ASC
            """)
            rows = cur.fetchall()
            first_run = False

        else:
            cur.execute("""
                SELECT instrument_key, ts, open, high, low, close, volume
                FROM trading_os_pro.ohlc_1m
                WHERE ts > %s
                ORDER BY ts ASC
            """, (last_processed_ts,))
            rows = cur.fetchall()

        if not rows:
            print("⏳ Waiting for new candles...")
            time.sleep(5)
            continue

        for r in rows:
            instrument, ts, o, h, l, c, v = r

            o = float(o)
            c = float(c)

            if c > o * 1.01:
                signal = "BUY"
                strength = (c - o) / o

            elif c < o * 0.99:
                signal = "SELL"
                strength = (o - c) / o

            else:
                continue

            cur.execute("""
                INSERT INTO trading_os_pro.signals
                (instrument_key, ts, signal, strength, price)
                VALUES (%s, %s, %s, %s, %s)
            """, (instrument, ts, signal, strength, c))

        conn.commit()

        last_processed_ts = rows[-1][1]

        print(f"📊 New signals processed: {len(rows)} | Last TS: {last_processed_ts}")

    except Exception as e:
        conn.rollback()
        print("❌ Signal error:", e)
        time.sleep(5)
