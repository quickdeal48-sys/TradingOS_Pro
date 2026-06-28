-- ============================================================
-- TradingOS Research Pipeline
-- Script : 05_pipeline_summary.sql
--
-- Purpose
--     Research Summary Report
--
-- Dataset
--     GOLD_2026_06_25
-- ============================================================

\timing on

\echo ''
\echo '============================================'
\echo ' TradingOS Research Summary V2.2'
\echo '============================================'

------------------------------------------------------------
-- DATASET
------------------------------------------------------------

SELECT
    version_name,
    frozen_on,
    rows,
    symbols,
    last_trade_date
FROM research.dataset_versions
ORDER BY frozen_on DESC
LIMIT 1;

------------------------------------------------------------
-- PIPELINE RUNS
------------------------------------------------------------

SELECT
    stage,
    status,
    run_start
FROM research.pipeline_runs
ORDER BY run_id;

------------------------------------------------------------
-- WALKFORWARD SUMMARY
------------------------------------------------------------

SELECT

    COUNT(*) AS trades,

    COUNT(DISTINCT symbol) AS symbols,

    ROUND(AVG(return_1d)::numeric,6) AS avg_1d,

    ROUND(AVG(return_5d)::numeric,6) AS avg_5d,

    ROUND(AVG(return_10d)::numeric,6) AS avg_10d,

    ROUND(AVG(return_20d)::numeric,6) AS avg_20d

FROM research.momentum_walkforward_v2_2;

------------------------------------------------------------
-- WIN RATE
------------------------------------------------------------

SELECT

ROUND
(
100.0*AVG((return_1d>0)::int),
2
) AS win_1d,

ROUND
(
100.0*AVG((return_5d>0)::int),
2
) AS win_5d,

ROUND
(
100.0*AVG((return_10d>0)::int),
2
) AS win_10d,

ROUND
(
100.0*AVG((return_20d>0)::int),
2
) AS win_20d

FROM research.momentum_walkforward_v2_2;

------------------------------------------------------------
-- RANK PERFORMANCE
------------------------------------------------------------

SELECT

momentum_rank,

COUNT(*) trades,

ROUND(AVG(return_20d)::numeric,6) avg_return_20d,

ROUND
(
100.0*AVG((return_20d>0)::int),
2
) AS win_rate

FROM research.momentum_walkforward_v2_2

GROUP BY momentum_rank

ORDER BY momentum_rank;

------------------------------------------------------------
-- BEST 20-DAY TRADES
------------------------------------------------------------

SELECT

trade_date,

symbol,

momentum_rank,

ROUND(return_20d::numeric,6) return_20d

FROM research.momentum_walkforward_v2_2

ORDER BY return_20d DESC

LIMIT 20;

------------------------------------------------------------
-- WORST 20-DAY TRADES
------------------------------------------------------------

SELECT

trade_date,

symbol,

momentum_rank,

ROUND(return_20d::numeric,6) return_20d

FROM research.momentum_walkforward_v2_2

ORDER BY return_20d

LIMIT 20;

------------------------------------------------------------
-- PIPELINE STATUS
------------------------------------------------------------

SELECT

CASE

WHEN
(
SELECT COUNT(*)
FROM research.vw_eod_bad_prices
)=0

AND

(
SELECT COUNT(*)
FROM research.vw_eod_duplicate_rows
)=0

THEN

'RESEARCH DATASET VERIFIED'

ELSE

'CHECK DATASET'

END AS status;

\echo ''
\echo '============================================'
\echo ' End of Research Summary'
\echo '============================================'
