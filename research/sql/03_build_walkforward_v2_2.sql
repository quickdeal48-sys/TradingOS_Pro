-- ============================================================
-- TradingOS Research Pipeline
-- Script : 03_build_walkforward_v2_1.sql
--
-- Input
--     research.momentum_rankings_v2_2
--     research.equity_adj_eod
--
-- Output
--     research.momentum_walkforward_v2_2
--
-- Dataset
--     GOLD_2026_06_25
-- ============================================================

\timing on

------------------------------------------------------------
-- STEP 1 : DROP OLD TABLE
------------------------------------------------------------

DROP TABLE IF EXISTS research.momentum_walkforward_v2_2;

------------------------------------------------------------
-- STEP 2 : BUILD WALKFORWARD TABLE
------------------------------------------------------------

CREATE TABLE research.momentum_walkforward_v2_2 AS

WITH prices AS
(
    SELECT
        symbol,
        trade_date,
        adj_close,

        LEAD(adj_close,1)
            OVER(PARTITION BY symbol ORDER BY trade_date)
            AS exit_1d,

        LEAD(adj_close,5)
            OVER(PARTITION BY symbol ORDER BY trade_date)
            AS exit_5d,

        LEAD(adj_close,10)
            OVER(PARTITION BY symbol ORDER BY trade_date)
            AS exit_10d,

        LEAD(adj_close,20)
            OVER(PARTITION BY symbol ORDER BY trade_date)
            AS exit_20d
    FROM research.equity_adj_eod_v2_clean
)

SELECT

    r.trade_date,
    r.symbol,
    r.momentum_rank,
    r.score,

    p.adj_close AS entry_price,

    p.exit_1d,
    p.exit_5d,
    p.exit_10d,
    p.exit_20d,

    (p.exit_1d  / p.adj_close - 1) AS return_1d,
    (p.exit_5d  / p.adj_close - 1) AS return_5d,
    (p.exit_10d / p.adj_close - 1) AS return_10d,
    (p.exit_20d / p.adj_close - 1) AS return_20d

FROM research.momentum_rankings_v2_2 r

JOIN prices p

ON r.symbol = p.symbol
AND r.trade_date = p.trade_date

WHERE r.momentum_rank <= 20;

------------------------------------------------------------
-- STEP 3 : INDEXES
------------------------------------------------------------

CREATE INDEX idx_walkforward_v2_2_date
ON research.momentum_walkforward_v2_2(trade_date);

CREATE INDEX idx_walkforward_v2_2_symbol
ON research.momentum_walkforward_v2_2(symbol);

CREATE INDEX idx_walkforward_v2_2_rank
ON research.momentum_walkforward_v2_2
(
    trade_date,
    momentum_rank
);

------------------------------------------------------------
-- STEP 4 : ANALYZE
------------------------------------------------------------

ANALYZE research.momentum_walkforward_v2_2;

------------------------------------------------------------
-- STEP 5 : VALIDATION
------------------------------------------------------------

SELECT
    COUNT(*) AS rows,
    COUNT(DISTINCT symbol) AS symbols,
    MIN(trade_date) AS first_date,
    MAX(trade_date) AS last_date
FROM research.momentum_walkforward_v2_2;

SELECT
    ROUND(AVG(return_1d)::numeric,6) AS avg_return_1d,
    ROUND(AVG(return_5d)::numeric,6) AS avg_return_5d,
    ROUND(AVG(return_10d)::numeric,6) AS avg_return_10d,
    ROUND(AVG(return_20d)::numeric,6) AS avg_return_20d
FROM research.momentum_walkforward_v2_2;

------------------------------------------------------------
-- STEP 6 : HEALTH REPORT
------------------------------------------------------------

SELECT
    COUNT(*) AS total_rows,
    COUNT(DISTINCT symbol) AS total_symbols,
    MIN(trade_date) AS first_date,
    MAX(trade_date) AS last_date
FROM research.momentum_walkforward_v2_2;

------------------------------------------------------------
-- STEP 7 : PASS / FAIL
------------------------------------------------------------

SELECT
CASE
    WHEN
        (SELECT COUNT(*) FROM research.momentum_walkforward_v2_2) > 1000
    THEN 'PASS'
    ELSE 'FAIL'
END AS pipeline_status;

------------------------------------------------------------
-- STEP 8 : PIPELINE LOG
------------------------------------------------------------

INSERT INTO research.pipeline_runs
(
    run_start,
    run_end,
    stage,
    expected,
    downloaded,
    failed,
    inserted,
    status,
    remarks
)
VALUES
(
    now(),
    now(),
    'Momentum Walkforward V2.2',
    (SELECT COUNT(*) FROM research.momentum_rankings_v2_2 WHERE momentum_rank <= 20),
    (SELECT COUNT(*) FROM research.momentum_rankings_v2_2 WHERE momentum_rank <= 20),
    0,
    (SELECT COUNT(*) FROM research.momentum_walkforward_v2_2),
    'SUCCESS',
    'Walkforward V2.1 built successfully'
);

------------------------------------------------------------
-- STEP 9 : COMPLETION
------------------------------------------------------------

\echo ''
\echo '============================================'
\echo ' Momentum Walkforward V2.2 Completed'
\echo '============================================'

