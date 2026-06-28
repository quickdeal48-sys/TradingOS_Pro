DROP TABLE IF EXISTS research.momentum_base_T50;

CREATE TABLE research.momentum_base_T50 AS

WITH px AS
(
    SELECT
        e.symbol,
        e.trade_date,
        e.adj_close AS close,
        e.volume,

        LAG(e.adj_close,20)
            OVER (
                PARTITION BY e.symbol
                ORDER BY e.trade_date
            ) AS close_20d,

        LAG(e.adj_close,60)
            OVER (
                PARTITION BY e.symbol
                ORDER BY e.trade_date
            ) AS close_60d,

        AVG(NULLIF(e.volume,0))
            OVER (
                PARTITION BY e.symbol
                ORDER BY e.trade_date
                ROWS BETWEEN 20 PRECEDING
                     AND 1 PRECEDING
            ) AS avg_vol_20d

    FROM research.equity_adj_eod_v2_clean e

    JOIN research.research_universe_20260624 u
      ON e.symbol = u.symbol

    JOIN research.daily_turnover_percentiles d
      ON e.trade_date = d.trade_date

    WHERE e.adj_close > 0

      AND e.trade_date >= DATE '2015-01-01'

      AND (e.close * e.volume) >= d.median_turnover

)

SELECT

    symbol,
    trade_date,
    close,
    volume,

    (close / close_20d - 1) AS ret_20d,

    (close / close_60d - 1) AS ret_60d,

    CASE
        WHEN avg_vol_20d > 0
        THEN volume::numeric / avg_vol_20d
        ELSE 0
    END AS vol_ratio,

    (
          0.40 * (close / close_20d - 1)
        + 0.40 * (close / close_60d - 1)
        + 0.20 *
          LEAST(
                CASE
                    WHEN avg_vol_20d > 0
                    THEN volume::numeric / avg_vol_20d
                    ELSE 0
                END,
                5
          ) / 5.0

    ) AS score

FROM px

WHERE close > 0
  AND close_20d > 0
  AND close_60d > 0;

CREATE INDEX idx_momentum_base_T50_symbol_date
ON research.momentum_base_T50(symbol, trade_date);

CREATE INDEX idx_momentum_base_T50_date
ON research.momentum_base_T50(trade_date);

ANALYZE research.momentum_base_T50;

SELECT
    COUNT(*) AS rows,
    COUNT(DISTINCT symbol) AS symbols,
    MIN(trade_date) AS first_date,
    MAX(trade_date) AS last_date
FROM research.momentum_base_T50;
