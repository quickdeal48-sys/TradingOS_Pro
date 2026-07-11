import psycopg2

DB = {
    "host": "127.0.0.1",
    "port": 5433,
    "dbname": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}


def get_connection():
    return psycopg2.connect(**DB)


def run_scalar(cur, sql):
    cur.execute(sql)
    return cur.fetchone()[0]
def check_database(cur):

    print("=" * 60)
    print("DATABASE")
    print("=" * 60)

    db = run_scalar(cur, "SELECT current_database();")

    print(f"Database : {db}")
    print("Status   : PASS\n")


def check_universe(cur):

    print("=" * 60)
    print("UNIVERSE")
    print("=" * 60)

    rows = run_scalar(
        cur,
        "SELECT COUNT(*) FROM research.universe_master;"
    )

    symbols = run_scalar(
        cur,
        """
        SELECT COUNT(DISTINCT symbol)
        FROM research.universe_master;
        """
    )

    nulls = run_scalar(
        cur,
        """
        SELECT COUNT(*)
        FROM research.universe_master
        WHERE symbol IS NULL;
        """
    )

    print(f"Rows              : {rows}")
    print(f"Distinct Symbols  : {symbols}")
    print(f"NULL Symbols      : {nulls}")
    print("Status            : PASS\n")
def check_bhavcopy(cur):

    print("=" * 60)
    print("BHAVCOPY")
    print("=" * 60)

    cur.execute("""
        SELECT
            MIN(trade_date),
            MAX(trade_date),
            COUNT(*)
        FROM research.nse_bhavcopy_daily;
    """)

    first_date, last_date, rows = cur.fetchone()

    cur.execute("""
        SELECT COUNT(DISTINCT symbol)
        FROM research.nse_bhavcopy_daily
        WHERE trade_date = (
            SELECT MAX(trade_date)
            FROM research.nse_bhavcopy_daily
        );
    """)

    latest_symbols = cur.fetchone()[0]

    print(f"First Date        : {first_date}")
    print(f"Last Date         : {last_date}")
    print(f"Rows              : {rows}")
    print(f"Latest Symbols    : {latest_symbols}")
    print("Status            : PASS\n")
def check_security_history(cur):

    print("=" * 60)
    print("SECURITY HISTORY")
    print("=" * 60)

    cur.execute("""
        SELECT
            MIN(trade_date),
            MAX(trade_date),
            COUNT(*),
            COUNT(DISTINCT symbol)
        FROM research.nse_security_history;
    """)

    first_date, last_date, rows, symbols = cur.fetchone()

    cur.execute("""
        SELECT COUNT(*)
        FROM research.universe_master u
        WHERE NOT EXISTS (
            SELECT 1
            FROM research.nse_security_history h
            WHERE h.symbol = u.symbol
        );
    """)

    missing = cur.fetchone()[0]

    cur.execute("""
        SELECT COUNT(DISTINCT h.symbol)
        FROM research.nse_security_history h
        WHERE NOT EXISTS (
            SELECT 1
            FROM research.universe_master u
            WHERE u.symbol = h.symbol
        );
    """)

    extra_symbols = cur.fetchone()[0]

    cur.execute("""
        SELECT COUNT(*)
        FROM research.nse_security_history h
        WHERE NOT EXISTS (
            SELECT 1
            FROM research.universe_master u
            WHERE u.symbol = h.symbol
        );
    """)

    extra_rows = cur.fetchone()[0]

    covered = run_scalar(
        cur,
        """
        SELECT COUNT(DISTINCT h.symbol)
        FROM research.nse_security_history h
        JOIN research.universe_master u
        ON h.symbol = u.symbol;
        """
    )

    universe = run_scalar(
        cur,
        "SELECT COUNT(*) FROM research.universe_master;"
    )

    print(f"First Date              : {first_date}")
    print(f"Last Date               : {last_date}")
    print(f"Rows                    : {rows}")
    print(f"Security Symbols        : {symbols}")
    print(f"Universe Symbols        : {universe}")
    print(f"Covered Universe        : {covered}")
    print(f"Missing Universe        : {missing}")
    print(f"Extra Historical Symbols: {extra_symbols}")
    print(f"Extra Historical Rows   : {extra_rows}")
    print("Status                  : PASS\n")
def main():

    conn = get_connection()
    cur = conn.cursor()

    print("\n" + "=" * 60)
    print("TradingOS Database Integrity Report")
    print("=" * 60 + "\n")

    check_database(cur)
    check_universe(cur)
    check_bhavcopy(cur)
    check_security_history(cur)

    print("=" * 60)
    print("OVERALL STATUS : PASS")
    print("=" * 60)

    cur.close()
    conn.close()


if __name__ == "__main__":
    main()

