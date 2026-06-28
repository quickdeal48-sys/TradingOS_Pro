import psycopg2

DB = {
    "host": "127.0.0.1",
    "port": 5433,
    "database": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}

SQL = """
DROP TABLE IF EXISTS research.momentum_base_v2;

CREATE TABLE research.momentum_base_v2 AS
WITH px AS (
    SELECT
        e.symbol,
        e.trade_date,
        e.adj_close AS close,
        e.volume,
        LAG(e.adj_close, 20) OVER (
            PARTITION BY e.symbol ORDER BY e.trade_date
        ) AS close_20d,
        LAG(e.adj_close, 60) OVER (
            PARTITION BY e.symbol ORDER BY e.trade_date
        ) AS close_60d,
        AVG(NULLIF(e.volume,0)) OVER (
            PARTITION BY e.symbol
            ORDER BY e.trade_date
            ROWS BETWEEN 20 PRECEDING AND 1 PRECEDING
        ) AS avg_vol_20d
    FROM research.vw_equity_adj_eod_clean e
    JOIN research.research_universe_20260624 u
      ON e.symbol = u.symbol
    WHERE e.trade_date >= '2015-01-01'
)
SELECT
    symbol,
    trade_date,
    close,
    volume,
    (close / close_20d - 1) AS ret_20d,
    (close / close_60d - 1) AS ret_60d,
    CASE
        WHEN avg_vol_20d > 0 THEN volume / avg_vol_20d
        ELSE 0
    END AS vol_ratio,
    (
        0.40 * (close / close_20d - 1)
      + 0.40 * (close / close_60d - 1)
      + 0.20 * LEAST(
            CASE
                WHEN avg_vol_20d > 0 THEN volume / avg_vol_20d
                ELSE 0
            END,
            5
        ) / 5.0
    ) AS score
FROM px
WHERE close > 0
  AND close_20d > 0
  AND close_60d > 0;

CREATE INDEX idx_momentum_base_v2_symbol_date
ON research.momentum_base_v2(symbol, trade_date);

CREATE INDEX idx_momentum_base_v2_date
ON research.momentum_base_v2(trade_date);
"""

def main():
    conn = psycopg2.connect(**DB)
    conn.autocommit = True
    cur = conn.cursor()
    print("Building research.momentum_base_v2...")
    cur.execute(SQL)
    cur.close()
    conn.close()
    print("Done.")

if __name__ == "__main__":
    main()
