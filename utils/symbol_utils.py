import pandas as pd

def get_symbol_map(conn):
    df = pd.read_sql("""
        SELECT instrument_key, symbol, name
        FROM trading_os_pro.instrument_master
    """, conn)

    symbol_map = dict(zip(df["instrument_key"], df["symbol"]))
    name_map = dict(zip(df["instrument_key"], df["name"]))

    return symbol_map, name_map
