-- ============================================================
-- TradingOS AI Research
-- Script : 16_turnover_distribution.sql
-- Purpose: Market Structure Report - Turnover Distribution
-- Version: 1.0
-- ============================================================

\timing on

\echo ''
\echo '============================================'
\echo ' Turnover Distribution Report'
\echo '============================================'

------------------------------------------------------------
-- REPORT 1 : OVERALL STATISTICS
------------------------------------------------------------

SELECT
    COUNT(*) AS observations,
    COUNT(DISTINCT symbol) AS symbols,

    ROUND(MIN(turnover)::numeric,2) AS min_turnover,
    ROUND(AVG(turnover)::numeric,2) AS avg_turnover,
    ROUND(MAX(turnover)::numeric,2) AS max_turnover

FROM
(
    SELECT
        symbol,
        trade_date,
        close * volume AS turnover
    FROM research.equity_adj_eod_v2_clean
    WHERE volume > 0
) t;

------------------------------------------------------------
-- REPORT 2 : TURNOVER PERCENTILES
------------------------------------------------------------

SELECT
    ROUND(percentile_cont(0.05) WITHIN GROUP (ORDER BY turnover)::numeric,2) AS p05,
    ROUND(percentile_cont(0.10) WITHIN GROUP (ORDER BY turnover)::numeric,2) AS p10,
    ROUND(percentile_cont(0.25) WITHIN GROUP (ORDER BY turnover)::numeric,2) AS p25,
    ROUND(percentile_cont(0.50) WITHIN GROUP (ORDER BY turnover)::numeric,2) AS median,
    ROUND(percentile_cont(0.75) WITHIN GROUP (ORDER BY turnover)::numeric,2) AS p75,
    ROUND(percentile_cont(0.90) WITHIN GROUP (ORDER BY turnover)::numeric,2) AS p90,
    ROUND(percentile_cont(0.95) WITHIN GROUP (ORDER BY turnover)::numeric,2) AS p95,
    ROUND(percentile_cont(0.99) WITHIN GROUP (ORDER BY turnover)::numeric,2) AS p99

FROM
(
    SELECT
        close * volume AS turnover
    FROM research.equity_adj_eod_v2_clean
    WHERE volume > 0
) t;

------------------------------------------------------------
-- REPORT 3 : YEARLY TURNOVER
------------------------------------------------------------

SELECT
    EXTRACT(YEAR FROM trade_date) AS year,

    COUNT(*) AS observations,

    ROUND(AVG(close*volume)::numeric,2) AS avg_turnover,

    ROUND(
        percentile_cont(0.50)
        WITHIN GROUP
        (
            ORDER BY close*volume
        )::numeric,
        2
    ) AS median_turnover,

    ROUND(
        percentile_cont(0.90)
        WITHIN GROUP
        (
            ORDER BY close*volume
        )::numeric,
        2
    ) AS p90_turnover

FROM research.equity_adj_eod_v2_clean

WHERE volume > 0

GROUP BY year

ORDER BY year;

------------------------------------------------------------
-- REPORT 4 : SURVIVAL COUNTS
------------------------------------------------------------

SELECT

COUNT(*) FILTER
(
WHERE close*volume >= 2000000
) AS above_20_lakh,

COUNT(*) FILTER
(
WHERE close*volume >= 5000000
) AS above_50_lakh,

COUNT(*) FILTER
(
WHERE close*volume >= 10000000
) AS above_1_crore,

COUNT(*) FILTER
(
WHERE close*volume >= 20000000
) AS above_2_crore,

COUNT(*) FILTER
(
WHERE close*volume >= 50000000
) AS above_5_crore

FROM research.equity_adj_eod_v2_clean

WHERE volume>0;

------------------------------------------------------------
-- REPORT 5 : HIGHEST TURNOVER
------------------------------------------------------------

SELECT

trade_date,
symbol,

ROUND((close*volume)::numeric,2) AS turnover

FROM research.equity_adj_eod_v2_clean

WHERE volume>0

ORDER BY turnover DESC

LIMIT 20;

------------------------------------------------------------
-- REPORT 6 : LOWEST TURNOVER
------------------------------------------------------------

SELECT

trade_date,
symbol,

ROUND((close*volume)::numeric,2) AS turnover

FROM research.equity_adj_eod_v2_clean

WHERE volume>0

ORDER BY turnover

LIMIT 20;

\echo ''
\echo '============================================'
\echo ' End of Turnover Report'
\echo '============================================'
