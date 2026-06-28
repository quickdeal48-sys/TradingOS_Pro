-- ============================================================
-- TradingOS Research Pipeline
-- Script : 08_price_discontinuity_audit.sql
--
-- Detect abnormal historical price discontinuities
--
-- Input
--     research.equity_adj_eod_v2
--
-- Output
--     research.price_discontinuity_audit
-- ============================================================

\timing on

\echo ''
\echo '============================================'
\echo ' Price Discontinuity Audit'
\echo '============================================'

------------------------------------------------------------
-- STEP 1 : DROP OLD TABLE
------------------------------------------------------------

DROP TABLE IF EXISTS research.price_discontinuity_audit;

------------------------------------------------------------
-- STEP 2 : BUILD AUDIT TABLE
------------------------------------------------------------

CREATE TABLE research.price_discontinuity_audit AS

WITH prices AS
(
    SELECT

        symbol,

        trade_date,

        adj_close,

        LAG(adj_close)
        OVER
        (
            PARTITION BY symbol
            ORDER BY trade_date
        ) AS previous_adj_close

    FROM research.equity_adj_eod_v2
)

SELECT

    symbol,

    trade_date,

    previous_adj_close,

    adj_close,

    ROUND
    (
        (adj_close / previous_adj_close)::numeric,
        6
    ) AS jump_ratio,

    CASE

        WHEN previous_adj_close IS NULL
        THEN 'FIRST_RECORD'

        WHEN adj_close / previous_adj_close >= 5
        THEN 'UPWARD_DISCONTINUITY'

        WHEN adj_close / previous_adj_close <= 0.20
        THEN 'DOWNWARD_DISCONTINUITY'

        ELSE 'NORMAL'

    END AS classification

FROM prices;

------------------------------------------------------------
-- STEP 3 : INDEXES
------------------------------------------------------------

CREATE INDEX idx_discontinuity_symbol
ON research.price_discontinuity_audit(symbol);

CREATE INDEX idx_discontinuity_date
ON research.price_discontinuity_audit(trade_date);

CREATE INDEX idx_discontinuity_class
ON research.price_discontinuity_audit(classification);

ANALYZE research.price_discontinuity_audit;

------------------------------------------------------------
-- STEP 4 : SUMMARY
------------------------------------------------------------

SELECT
    classification,
    COUNT(*) AS rows
FROM research.price_discontinuity_audit
GROUP BY classification
ORDER BY classification;

------------------------------------------------------------
-- STEP 5 : WORST DISCONTINUITIES
------------------------------------------------------------

SELECT

    symbol,

    trade_date,

    previous_adj_close,

    adj_close,

    jump_ratio,

    classification

FROM research.price_discontinuity_audit

WHERE classification <> 'NORMAL'
  AND classification <> 'FIRST_RECORD'

ORDER BY

    CASE
        WHEN jump_ratio > 1
        THEN jump_ratio
        ELSE 1 / jump_ratio
    END DESC

LIMIT 100;

------------------------------------------------------------
-- STEP 6 : IMAGICAA
------------------------------------------------------------

SELECT *

FROM research.price_discontinuity_audit

WHERE symbol='IMAGICAA'

AND classification <> 'NORMAL'

ORDER BY trade_date;

------------------------------------------------------------
-- STEP 7 : STATUS
------------------------------------------------------------

SELECT

CASE

WHEN EXISTS
(
    SELECT 1
    FROM research.price_discontinuity_audit
    WHERE classification<>'NORMAL'
      AND classification<>'FIRST_RECORD'
)

THEN
'DISCONTINUITIES DETECTED'

ELSE
'NO DISCONTINUITIES'

END AS audit_status;

\echo ''
\echo '============================================'
\echo ' Price Discontinuity Audit Complete'
\echo '============================================'
