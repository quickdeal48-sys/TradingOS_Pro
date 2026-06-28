\timing on

\echo
\echo ============================================
\echo Compare Old vs Clean Research Pipeline
\echo ============================================

------------------------------------------------------------
-- Overall Performance
------------------------------------------------------------

SELECT
    COUNT(*) AS trades,
    COUNT(DISTINCT symbol) AS symbols,
    ROUND(AVG(return_1d),6)  AS avg_1d,
    ROUND(AVG(return_5d),6)  AS avg_5d,
    ROUND(AVG(return_10d),6) AS avg_10d,
    ROUND(AVG(return_20d),6) AS avg_20d
FROM research.momentum_walkforward_v2_1;

------------------------------------------------------------
-- Win Rates
------------------------------------------------------------

SELECT
    ROUND(100.0*AVG((return_1d  >0)::int),2) AS win_1d,
    ROUND(100.0*AVG((return_5d  >0)::int),2) AS win_5d,
    ROUND(100.0*AVG((return_10d >0)::int),2) AS win_10d,
    ROUND(100.0*AVG((return_20d >0)::int),2) AS win_20d
FROM research.momentum_walkforward_v2_1;

------------------------------------------------------------
-- Momentum Rank Performance
------------------------------------------------------------

SELECT
    momentum_rank,
    COUNT(*) trades,
    ROUND(AVG(return_20d),6) avg_return_20d,
    ROUND(
        100.0 *
        AVG((return_20d > 0)::int),
        2
    ) AS win_rate
FROM research.momentum_walkforward_v2_1
GROUP BY momentum_rank
ORDER BY momentum_rank;

------------------------------------------------------------
-- Return Distribution
------------------------------------------------------------

SELECT
    ROUND(MIN(return_20d),6) AS minimum,
    ROUND(
        PERCENTILE_CONT(0.25)
        WITHIN GROUP (ORDER BY return_20d),
        6
    ) AS q1,
    ROUND(
        PERCENTILE_CONT(0.50)
        WITHIN GROUP (ORDER BY return_20d),
        6
    ) AS median,
    ROUND(
        PERCENTILE_CONT(0.75)
        WITHIN GROUP (ORDER BY return_20d),
        6
    ) AS q3,
    ROUND(MAX(return_20d),6) AS maximum;

------------------------------------------------------------
-- Best Trades
------------------------------------------------------------

SELECT
    trade_date,
    symbol,
    momentum_rank,
    ROUND(return_20d,6) AS return_20d
FROM research.momentum_walkforward_v2_1
ORDER BY return_20d DESC
LIMIT 20;

------------------------------------------------------------
-- Worst Trades
------------------------------------------------------------

SELECT
    trade_date,
    symbol,
    momentum_rank,
    ROUND(return_20d,6) AS return_20d
FROM research.momentum_walkforward_v2_1
ORDER BY return_20d
LIMIT 20;

------------------------------------------------------------
-- Extreme Returns (>200%)
------------------------------------------------------------

SELECT
    COUNT(*) AS returns_above_200pct
FROM research.momentum_walkforward_v2_1
WHERE return_20d > 2;

------------------------------------------------------------
-- Extreme Losses (<-90%)
------------------------------------------------------------

SELECT
    COUNT(*) AS returns_below_minus90pct
FROM research.momentum_walkforward_v2_1
WHERE return_20d < -0.90;

------------------------------------------------------------
-- Pipeline Health
------------------------------------------------------------

SELECT
    CASE
        WHEN COUNT(*)=0 THEN 'PASS'
        ELSE 'CHECK'
    END AS pipeline_status
FROM research.momentum_walkforward_v2_1
WHERE entry_price <=0
   OR exit_20d <=0;

\echo
\echo ============================================
\echo Compare Report Complete
\echo ============================================
