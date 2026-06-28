from pathlib import Path
from io import StringIO

import pandas as pd
import psycopg2

ROOT = Path("/mnt/e/Trading/TradingOS_Pro/kite_1m__DATE")

DSN = "dbname=trading user=postgres password=StrongPass123 host=127.0.0.1 port=5433"


def get_symbols(conn):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT symbol
            FROM kite.universe_overlap
            ORDER BY symbol
        """)
        return [r[0] for r in cur.fetchall()]


def already_loaded(conn, symbol):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT 1
            FROM kite.load_log
            WHERE symbol=%s
              AND file_name='ALL_FILES'
            LIMIT 1
        """, (symbol,))
        return cur.fetchone() is not None


def copy_df(conn, df):
    buf = StringIO()
    df.to_csv(buf, index=False, header=False)
    buf.seek(0)

    with conn.cursor() as cur:
        cur.copy_expert("""
            COPY kite.ohlc_1m_raw
            (
                symbol,
                ts,
                open,
                high,
                low,
                close,
                volume,
                source_file
            )
            FROM STDIN WITH CSV
        """, buf)


def mark_loaded(conn, symbol, rows_loaded):
    with conn.cursor() as cur:
        cur.execute("""
            INSERT INTO kite.load_log
            (
                symbol,
                file_name,
                rows_loaded
            )
            VALUES (%s, %s, %s)
            ON CONFLICT DO NOTHING
        """, (symbol, "ALL_FILES", rows_loaded))

    conn.commit()


def main():
    conn = psycopg2.connect(DSN)

    symbols = get_symbols(conn)

    print(f"[info] symbols found: {len(symbols)}")

    total_rows = 0
    done = 0
    skipped = 0

    for symbol in symbols:

        if already_loaded(conn, symbol):
            skipped += 1
            print(f"[skip] {symbol}")
            continue

        folder = ROOT / symbol

        if not folder.exists():
            print(f"[missing-folder] {symbol}")
            continue

        files = sorted(folder.glob("*.csv"))

        if not files:
            print(f"[no-files] {symbol}")
            continue

        symbol_rows = 0

        print(f"[symbol] {symbol} files={len(files)}")

        try:

            for f in files:

                df = pd.read_csv(f)

                if df.empty:
                    continue

                df["volume"] = pd.to_numeric(
                    df["volume"],
                    errors="coerce"
                )

                df["volume"] = df["volume"].fillna(0)

                df.loc[
                    (df["volume"] < 0)
                    | (df["volume"] > 1000000000),
                    "volume"
                ] = 0

                df["volume"] = df["volume"].astype("int64")

                df = df.rename(columns={"date": "ts"})

                df["symbol"] = symbol
                df["source_file"] = f.name

                df = df[
                    [
                        "symbol",
                        "ts",
                        "open",
                        "high",
                        "low",
                        "close",
                        "volume",
                        "source_file",
                    ]
                ]

                copy_df(conn, df)

                symbol_rows += len(df)

            mark_loaded(conn, symbol, symbol_rows)

            total_rows += symbol_rows
            done += 1

            print(
                f"[ok] {symbol}: "
                f"rows={symbol_rows} "
                f"total_rows={total_rows}"
            )

        except Exception as e:

            conn.rollback()

            print(f"[error] {symbol}: {e}")

            raise

    conn.close()

    print(
        f"[done] loaded_symbols={done} "
        f"skipped={skipped} "
        f"total_rows={total_rows}"
    )


if __name__ == "__main__":
    main()
