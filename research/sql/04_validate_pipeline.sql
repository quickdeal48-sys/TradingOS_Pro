-- ============================================================
-- TradingOS Research Pipeline
-- Script : 04_validate_pipeline.sql
--
-- Purpose
--     Validate the complete Momentum V2.1 research pipeline
--
-- Dataset
--     GOLD_2026_06_25
-- ============================================================

\timing on

\echo ''
\echo '============================================'
\echo ' TradingOS Pipeline Validation'
\echo '============================================'

------------------------------------------------------------
-- DATASET VERSION
------------------------------------------------------------

SELECT *
FROM research.dataset_versions
ORDER BY frozen_on DESC
LIMIT 1;

------------------------------------------------------------
-- EOD DATASET
------------------------------------------------------------

SELECT
    COUNT(*) AS rows,
    COUNT(DISTINCT symbol) AS symbols,
    MIN(trade_date) AS first_date,
    MAX(trade_date) AS last_date
FROM research.equity_adj_eod;

------------------------------------------------------------
-- BAD PRICES
------------------------------------------------------------

SELECT
    COUNT(*) AS bad_price_rows
FROM research.vw_eod_bad_prices;

------------------------------------------------------------
-- DUPLICATE ROWS
------------------------------------------------------------

SELECT
    COUNT(*) AS duplicate_rows
FROM research.vw_eod_duplicate_rows;

------------------------------------------------------------
-- MOMENTUM BASE
------------------------------------------------------------

SELECT
    COUNT(*) AS rows,
    COUNT(DISTINCT symbol) AS symbols,
    MIN(trade_date) AS first_date,
    MAX(trade_date) AS last_date
FROM research.momentum_base_v2_1;

------------------------------------------------------------
-- MOMENTUM RANKINGS
------------------------------------------------------------

SELECT
    COUNT(*) AS rows,
    COUNT(DISTINCT symbol) AS symbols,
    MIN(trade_date) AS first_date,
    MAX(trade_date) AS last_date
FROM research.momentum_rankings_v2_1;

------------------------------------------------------------
-- WALKFORWARD
------------------------------------------------------------

SELECT
    COUNT(*) AS rows,
    COUNT(DISTINCT symbol) AS symbols,
    MIN(trade_date) AS first_date,
    MAX(trade_date) AS last_date
FROM research.momentum_walkforward_v2_1;

------------------------------------------------------------
-- PIPELINE RUN HISTORY
------------------------------------------------------------

SELECT
    run_id,
    stage,
    run_start,
    run_end,
    status
FROM research.pipeline_runs
ORDER BY run_id DESC
LIMIT 10;

------------------------------------------------------------
-- FINAL VALIDATION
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

AND

(
    SELECT COUNT(*)
    FROM research.momentum_base_v2_1
)>0

AND

(
    SELECT COUNT(*)
    FROM research.momentum_rankings_v2_1
)>0

AND

(
    SELECT COUNT(*)
    FROM research.momentum_walkforward_v2_1
)>0

THEN 'PIPELINE VALIDATION PASSED'

ELSE 'PIPELINE VALIDATION FAILED'

END AS validation_result;

\echo ''
\echo '============================================'
\echo ' Validation Complete'
\echo '============================================'
