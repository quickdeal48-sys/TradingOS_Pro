-- ============================================================
-- TradingOS AI Research
-- Script : 16B_daily_turnover_percentiles.sql
-- Purpose: Daily Market Liquidity Structure
-- Version: 1.0
-- ============================================================

\timing on

\echo ''
\echo '============================================'
\echo ' Daily Turnover Percentiles'
\echo '============================================'

------------------------------------------------------------
-- DAILY LIQUIDITY STRUCTURE
------------------------------------------------------------

DROP TABLE IF EXISTS research.daily_turnover_percentiles;

CREATE TABLE research.daily_turnover_percentiles AS

SELECT

    trade_date,

    COUNT(*) AS symbols,

    ROUND(
        percentile_cont(0.50)
        WITHIN GROUP
        (
            ORDER BY close * volume
        )::numeric,
        2
    ) AS median_turnover,

    ROUND(
        percentile_cont(0.75)
        WITHIN GROUP
        (
            ORDER BY close * volume
        )::numeric,
        2
    ) AS p75_turnover,

    ROUND(
        percentile_cont(0.90)
        WITHIN GROUP
        (
            ORDER BY close * volume
        )::numeric,
        2
    ) AS p90_turnover,

    ROUND(
        percentile_cont(0.95)
        WITHIN GROUP
        (
            ORDER BY close * volume
        )::numeric,
        2
    ) AS p95_turnover

FROM research.equity_adj_eod_v2_clean

WHERE volume > 0

GROUP BY trade_date

HAVING COUNT(*) >= 100

ORDER BY trade_date;

------------------------------------------------------------
-- INDEX
------------------------------------------------------------

CREATE INDEX idx_daily_turnover_percentiles
ON research.daily_turnover_percentiles(trade_date);

ANALYZE research.daily_turnover_percentiles;

------------------------------------------------------------
-- VALIDATION
------------------------------------------------------------

SELECT

COUNT(*) AS trading_days,

MIN(trade_date) AS first_day,

MAX(trade_date) AS last_day

FROM research.daily_turnover_percentiles;

------------------------------------------------------------
-- LATEST DAY
------------------------------------------------------------

SELECT *

FROM research.daily_turnover_percentiles

WHERE trade_date =
(
    SELECT MAX(trade_date)
    FROM research.daily_turnover_percentiles
);

------------------------------------------------------------
-- SAMPLE HISTORY
------------------------------------------------------------

SELECT *

FROM research.daily_turnover_percentiles

ORDER BY trade_date

LIMIT 20;

\echo ''
\echo '============================================'
\echo ' Daily Turnover Percentiles Complete'
\echo '============================================'
