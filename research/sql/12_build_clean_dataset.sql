\timing on

------------------------------------------------------------
-- Rebuild clean EOD dataset
------------------------------------------------------------

DROP TABLE IF EXISTS research.equity_adj_eod_v2_clean;

CREATE TABLE research.equity_adj_eod_v2_clean AS

SELECT *
FROM research.equity_adj_eod_v2 e

WHERE NOT EXISTS
(
    SELECT 1
    FROM research.corporate_action_windows_merged w
    WHERE w.action = 'REMOVE'
      AND w.symbol = e.symbol
      AND e.trade_date BETWEEN w.start_date AND w.end_date
)

AND e.open > 0
AND e.high > 0
AND e.low > 0
AND e.close > 0
AND e.adj_close > 0;

------------------------------------------------------------
-- Primary Key
------------------------------------------------------------

ALTER TABLE research.equity_adj_eod_v2_clean
ADD PRIMARY KEY (symbol, trade_date);

------------------------------------------------------------
-- Index
------------------------------------------------------------

CREATE INDEX idx_eod_v2_clean_trade_date
ON research.equity_adj_eod_v2_clean(trade_date);

------------------------------------------------------------
-- Statistics
------------------------------------------------------------

ANALYZE research.equity_adj_eod_v2_clean;

------------------------------------------------------------
-- Summary
------------------------------------------------------------

SELECT
    COUNT(*) AS rows,
    COUNT(DISTINCT symbol) AS symbols
FROM research.equity_adj_eod_v2_clean;

\echo ''
\echo '============================================'
\echo ' Clean Dataset Build Complete'
\echo '============================================'
