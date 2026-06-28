-- ==========================================================
-- TradingOS Research Data Quality Report
-- ==========================================================

\timing on

------------------------------------------------------------
-- DATASET SUMMARY
------------------------------------------------------------

SELECT
'RAW DATASET' AS dataset,
COUNT(*) rows,
COUNT(DISTINCT symbol) symbols
FROM research.equity_adj_eod_v2

UNION ALL

SELECT
'CLEAN DATASET',
COUNT(*),
COUNT(DISTINCT symbol)
FROM research.equity_adj_eod_v2_clean;

------------------------------------------------------------
-- ROWS REMOVED
------------------------------------------------------------

SELECT
COUNT(*) AS removed_rows
FROM research.equity_adj_eod_v2 e
WHERE EXISTS
(
    SELECT 1
    FROM research.corporate_action_windows_merged w
    WHERE w.action='REMOVE'
      AND w.symbol=e.symbol
      AND e.trade_date BETWEEN w.start_date AND w.end_date
);

------------------------------------------------------------
-- DUPLICATE CHECK
------------------------------------------------------------

SELECT
COUNT(*) duplicate_rows
FROM
(
    SELECT
        symbol,
        trade_date,
        COUNT(*)
    FROM research.equity_adj_eod_v2_clean
    GROUP BY symbol,trade_date
    HAVING COUNT(*)>1
)x;

------------------------------------------------------------
-- INVALID PRICE CHECK
------------------------------------------------------------

SELECT
COUNT(*) invalid_prices
FROM research.equity_adj_eod_v2_clean
WHERE

open<=0
OR high<=0
OR low<=0
OR close<=0
OR adj_close<=0;

------------------------------------------------------------
-- NULL CHECK
------------------------------------------------------------

SELECT
COUNT(*) null_prices
FROM research.equity_adj_eod_v2_clean
WHERE

open IS NULL
OR high IS NULL
OR low IS NULL
OR close IS NULL
OR adj_close IS NULL;

------------------------------------------------------------
-- NEGATIVE VOLUME
------------------------------------------------------------

SELECT
COUNT(*) negative_volume
FROM research.equity_adj_eod_v2_clean
WHERE volume<0;

------------------------------------------------------------
-- CORPORATE ACTION SUMMARY
------------------------------------------------------------

SELECT
final_classification,
COUNT(*) events
FROM research.corporate_action_classifier
GROUP BY final_classification
ORDER BY final_classification;

------------------------------------------------------------
-- REMOVE WINDOWS
------------------------------------------------------------

SELECT
symbol,
start_date,
end_date,
reason
FROM research.corporate_action_windows_merged
WHERE action='REMOVE'
ORDER BY symbol,start_date;

\echo ''
\echo '============================================'
\echo ' DATA QUALITY REPORT COMPLETE'
\echo '============================================'
