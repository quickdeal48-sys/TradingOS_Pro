import zipfile
from pathlib import Path

import pandas as pd
import psycopg2
from io import StringIO


DB = {
    "host": "127.0.0.1",
    "port": 5433,
    "dbname": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}


ARCHIVE = Path(
    "/mnt/e/Trading_Data/NSE_Archives/2026/07/08/"
    "BhavCopy_NSE_FO_0_0_0_20260707_F_0000.csv.zip"
)


TABLE = "research.fo_bhavcopy_udiff_stage"


def get_connection():
    return psycopg2.connect(**DB)
def load_dataframe():

    with zipfile.ZipFile(ARCHIVE) as z:

        csv_name = z.namelist()[0]

        print("Reading:", csv_name)

        with z.open(csv_name) as f:

            df = pd.read_csv(
                f,
                low_memory=False
            )

    print(f"Rows : {len(df):,}")

    return df


def clean_dataframe(df):

    rename = {

        "TradDt": "trade_date",
        "BizDt": "business_date",

        "Sgmt": "segment",
        "Src": "source",

        "FinInstrmTp": "instrument_type",
        "FinInstrmId": "instrument_id",

        "ISIN": "isin",

        "TckrSymb": "symbol",

        "SctySrs": "security_series",

        "XpryDt": "expiry_date",
        "FininstrmActlXpryDt": "actual_expiry_date",

        "StrkPric": "strike_price",

        "OptnTp": "option_type",

        "FinInstrmNm": "instrument_name",

        "OpnPric": "open_price",
        "HghPric": "high_price",
        "LwPric": "low_price",
        "ClsPric": "close_price",
        "LastPric": "last_price",
        "PrvsClsgPric": "prev_close_price",
        "UndrlygPric": "underlying_price",
        "SttlmPric": "settlement_price",

        "OpnIntrst": "open_interest",
        "ChngInOpnIntrst": "change_in_open_interest",

        "TtlTradgVol": "traded_volume",
        "TtlTrfVal": "traded_value",
        "TtlNbOfTxsExctd": "number_of_trades",

        "SsnId": "session_id",

        "NewBrdLotQty": "board_lot_qty",

        "Rmks": "remarks",

        "Rsvd1": "reserved1",
        "Rsvd2": "reserved2",
        "Rsvd3": "reserved3",
        "Rsvd4": "reserved4",
    }

    df = df.rename(columns=rename)

    for c in [
        "trade_date",
        "business_date",
        "expiry_date",
        "actual_expiry_date"
    ]:

        df[c] = pd.to_datetime(df[c]).dt.date

    df["source_file"] = ARCHIVE.name

    return df
def copy_to_postgres(df):

    conn = get_connection()

    cur = conn.cursor()
    cur.execute("TRUNCATE TABLE research.fo_bhavcopy_udiff_stage;")

    buffer = StringIO()

    df.to_csv(
        buffer,
        index=False,
        header=False,
        na_rep=""
    )

    buffer.seek(0)

    columns = ",".join(df.columns)

    cur.copy_expert(
        f"""
        COPY {TABLE}
        ({columns})
        FROM STDIN
        WITH (
            FORMAT CSV
        )
        """,
        buffer
    )

    cur.execute("""
    INSERT INTO research.fo_bhavcopy_udiff
    SELECT *
    FROM research.fo_bhavcopy_udiff_stage
    ON CONFLICT (trade_date, instrument_id)
    DO NOTHING;
    """)

    rows_loaded = cur.rowcount

    cur.execute(
        """
        UPDATE research.nse_archive_inventory
        SET
            parsed = TRUE,
            parsed_at = now(),
            parser_version = '1.0',
            rows_loaded = %s
        WHERE filename = %s;
        """,
        (
            rows_loaded,
            ARCHIVE.name
        )
    )

    conn.commit()

    cur.close()

    conn.close()

    print(f"Rows loaded : {rows_loaded:,}")


def main():

    df = load_dataframe()

    df = clean_dataframe(df)

    copy_to_postgres(df)

    print("\n==========================")
    print("LOAD COMPLETE")
    print("==========================")


if __name__ == "__main__":

    main()

