import time
import pandas as pd

from download_nse_security_history_v3 import (
    get_session,
    fetch_window,
    normalize,
    insert_df,
    mark_completed,
    get_connection,
    REQUEST_DELAY,
)
FAILED_FILE = "failed_windows.csv"

failed = pd.read_csv(FAILED_FILE)

print(f"Windows to retry : {len(failed)}")
session = get_session()

requests_since_refresh = 0

success = 0
failed_again = []
for _, row in failed.iterrows():

    symbol = row["symbol"]
    from_date = row["from"]
    to_date = row["to"]
    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        """
        SELECT isin
        FROM research.universe_master
        WHERE symbol = %s
        """,
        (symbol,)
    )

    r = cur.fetchone()

    isin = r[0] if r else None

    cur.close()
    conn.close()


    print(f"\nRetrying {symbol} : {from_date} -> {to_date}")

    try:

        raw = fetch_window(
            session,
            symbol,
            from_date,
            to_date
        )

        requests_since_refresh += 1

        if requests_since_refresh >= 40:
            print("\nRefreshing NSE session...\n")
            session = get_session()
            requests_since_refresh = 0

        if raw.empty:
            print("No data")
            mark_completed(symbol, from_date, to_date)
            success += 1
            continue

        df = normalize(
            raw,
            symbol,
            isin
        )

        inserted = insert_df(df)

        print(f"Inserted : {inserted}")

        mark_completed(symbol, from_date, to_date)

        success += 1

        time.sleep(REQUEST_DELAY)

    except Exception as e:

        print(e)

        failed_again.append({
            "symbol": symbol,
            "from": from_date,
            "to": to_date,
            "error": str(e)
        })

        session = get_session()
        requests_since_refresh = 0
print("\n==========================")
print("RETRY COMPLETE")
print("==========================")
print(f"Recovered : {success}")
print(f"Still failed : {len(failed_again)}")

if failed_again:

    pd.DataFrame(failed_again).to_csv(
        "failed_windows_retry.csv",
        index=False
    )

    print("failed_windows_retry.csv written")

else:

    print("All failed windows recovered.")

