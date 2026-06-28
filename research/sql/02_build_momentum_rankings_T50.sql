-- ============================================================
-- TradingOS Research Pipeline
-- Script : 02_build_momentum_rankings_T50.sql
-- Version: T50
--
-- Input :
--     research.momentum_base_T50
--
-- Output:
--     research.momentum_rankings_T50
--
-- Dataset:
--     GOLD_2026_06_25
--
-- ============================================================

\timing on

------------------------------------------------------------
-- STEP 1 : DROP OLD TABLE
------------------------------------------------------------

DROP TABLE IF EXISTS research.momentum_rankings_T50;

------------------------------------------------------------
------------------------------------------------------------

------------------------------------------------------------
-- STEP 2 : BUILD RANKINGS
------------------------------------------------------------

CREATE TABLE research.momentum_rankings_T50 AS

SELECT
    trade_date,
    symbol,
    score,

    ROW_NUMBER() OVER
    (
        PARTITION BY trade_date
        ORDER BY score DESC,
                 symbol
    ) AS momentum_rank

FROM research.momentum_base_T50

WHERE score IS NOT NULL;

------------------------------------------------------------
------------------------------------------------------------

CREATE INDEX idx_momentum_rankings_T50_date
ON research.momentum_rankings_T50(trade_date);

CREATE INDEX idx_momentum_rankings_T50_symbol
ON research.momentum_rankings_T50(symbol);

CREATE INDEX idx_momentum_rankings_T50_rank
ON research.momentum_rankings_T50
(
    trade_date,
    momentum_rank
);

------------------------------------------------------------
------------------------------------------------------------

------------------------------------------------------------
-- STEP 4 : ANALYZE
------------------------------------------------------------

ANALYZE research.momentum_rankings_T50;

------------------------------------------------------------
------------------------------------------------------------

------------------------------------------------------------
-- STEP 5 : VALIDATION
------------------------------------------------------------

SELECT
    COUNT(*) AS rows,
    COUNT(DISTINCT symbol) AS symbols,
    MIN(trade_date) AS first_date,
    MAX(trade_date) AS last_date
FROM research.momentum_rankings_T50;
------------------------------------------------------------
-- VALIDATION : LATEST TRADING DAY
------------------------------------------------------------

SELECT
    COUNT(*) AS ranked_symbols,
    MIN(momentum_rank) AS first_rank,
    MAX(momentum_rank) AS last_rank
FROM research.momentum_rankings_T50
WHERE trade_date =
(
    SELECT MAX(trade_date)
    FROM research.momentum_rankings_T50
);

------------------------------------------------------------
-- VALIDATION : DUPLICATE RANKS
------------------------------------------------------------

SELECT
    trade_date,
    momentum_rank,
    COUNT(*)
FROM research.momentum_rankings_T50
GROUP BY trade_date, momentum_rank
HAVING COUNT(*) > 1;

------------------------------------------------------------
-- TOP 20
------------------------------------------------------------

SELECT
    momentum_rank,
    symbol,
    ROUND(score::numeric,6) AS score
FROM research.momentum_rankings_T50
WHERE trade_date =
(
    SELECT MAX(trade_date)
    FROM research.momentum_rankings_T50
)
ORDER BY momentum_rank
LIMIT 20;



------------------------------------------------------------
------------------------------------------------------------

------------------------------------------------------------
-- STEP 6 : HEALTH REPORT
------------------------------------------------------------

SELECT
    COUNT(*) AS total_rows,
    COUNT(DISTINCT symbol) AS total_symbols,
    MIN(trade_date) AS first_date,
    MAX(trade_date) AS last_date
FROM research.momentum_rankings_T50;

SELECT
    COUNT(*) AS latest_ranked_symbols,
    MIN(momentum_rank) AS first_rank,
    MAX(momentum_rank) AS last_rank,
    ROUND(MAX(score)::numeric,6) AS highest_score,
    ROUND(MIN(score)::numeric,6) AS lowest_score,
    ROUND(AVG(score)::numeric,6) AS average_score
FROM research.momentum_rankings_T50
WHERE trade_date =
(
    SELECT MAX(trade_date)
    FROM research.momentum_rankings_T50
);

SELECT
    COUNT(*) AS top20_count
FROM research.momentum_rankings_T50
WHERE trade_date =
(
    SELECT MAX(trade_date)
    FROM research.momentum_rankings_T50
)
AND momentum_rank <= 20;


------------------------------------------------------------
------------------------------------------------------------

------------------------------------------------------------
-- STEP 7 : PASS / FAIL
------------------------------------------------------------

SELECT
CASE
    WHEN
    (
        SELECT COUNT(*)
        FROM research.vw_eod_duplicate_rows
    ) = 0

    AND

    (
        SELECT COUNT(*)
        FROM research.momentum_rankings_T50
        WHERE trade_date =
        (
            SELECT MAX(trade_date)
            FROM research.momentum_rankings_T50
        )
    ) > 1000

    THEN
        'PASS'

    ELSE
        'FAIL'

END AS pipeline_status;


------------------------------------------------------------
------------------------------------------------------------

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
    'Momentum Rankings T50',
    (SELECT COUNT(*) FROM research.momentum_base_T50),
    (SELECT COUNT(*) FROM research.momentum_base_T50),
    0,
    (SELECT COUNT(*) FROM research.momentum_rankings_T50),
    'SUCCESS',
    'Momentum rankings rebuilt successfully'
);


------------------------------------------------------------
------------------------------------------------------------
-- STEP 9 : COMPLETION
------------------------------------------------------------

\echo ''
\echo '============================================'
\echo ' Momentum Rankings T50 Completed'
\echo '============================================'


