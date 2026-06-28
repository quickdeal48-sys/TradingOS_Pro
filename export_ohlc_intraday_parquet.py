import os
import pandas as pd
from sqlalchemy import create_engine

DB_URL = "postgresql+psycopg2://postgres:StrongPass123@127.0.0.1:5433/trading"
OUT_DIR = "/mnt/f/Archive/MarketVault/ohlc_intraday"
CHUNK = 1_000_000

os.makedirs(OUT_DIR, exist_ok=True)

engine = create_engine(DB_URL)

years = list(range(2018, 2027))

for yr in years:
    print(f"\n=== Exporting {yr} ===")

    q = f"""
    SELECT *
    FROM public.ohlc_intraday
    WHERE ts >= '{yr}-01-01'
      AND ts < '{yr+1}-01-01'
    ORDER BY ts
    """

    outfile = f"{OUT_DIR}/ohlc_intraday_{yr}.parquet"

    first = True
    total = 0

    for df in pd.read_sql(q, engine, chunksize=CHUNK):
        total += len(df)
        print(f"{yr}: chunk rows={len(df):,} total={total:,}")

        if first:
            df.to_parquet(
                outfile,
                engine="pyarrow",
                compression="snappy",
                index=False
            )
            first = False
        else:
            df.to_parquet(
                outfile.replace(".parquet", f"_{total}.parquet"),
                engine="pyarrow",
                compression="snappy",
                index=False
            )

    print(f"Finished {yr}")
