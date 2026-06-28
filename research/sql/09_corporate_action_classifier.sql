-- ============================================================
-- TradingOS Research Pipeline
-- Script : 09_corporate_action_classifier.sql
--
-- Purpose
--     Classify all detected discontinuities into:
--         KEEP
--         REVIEW
--         REMOVE
--         UNKNOWN
--
-- Dataset
--     YAHOO_V2_GOLD
-- ============================================================

\timing on

------------------------------------------------------------
-- STEP 1 : DROP OLD TABLE
------------------------------------------------------------

DROP TABLE IF EXISTS research.corporate_action_classifier;

------------------------------------------------------------
-- STEP 2 : BUILD CLASSIFICATION TABLE
------------------------------------------------------------

CREATE TABLE research.corporate_action_classifier AS

SELECT

    symbol,

    anomaly_start,

    anomaly_end,

    jump_ratio,

    next_jump_ratio,

    classification,

    next_classification,

    anomaly_type,

    CASE

        ----------------------------------------------------
        -- Known market-wide adjustment dates
        ----------------------------------------------------

        WHEN anomaly_start IN
        (
            DATE '2003-04-14',
            DATE '2003-04-15',
            DATE '2003-11-26',
            DATE '2003-11-27',
            DATE '2003-12-25',
            DATE '2003-12-26',
            DATE '2004-10-13',
            DATE '2004-10-14',
            DATE '2005-07-28',
            DATE '2005-07-29'
        )
        THEN 'KEEP'

        ----------------------------------------------------
        -- Verified vendor anomalies
        ----------------------------------------------------

        WHEN symbol = 'CYBERTECH'
         AND anomaly_start = DATE '2025-01-10'
        THEN 'REMOVE'

        WHEN symbol IN
        (
            'IMAGICAA',
            'AQYLON'
        )
        THEN 'REMOVE'

        WHEN symbol IN
        (
            'SEJALLTD',
            'SELMC'
        )
        THEN 'REVIEW'

        ----------------------------------------------------
        -- Extreme jumps
        ----------------------------------------------------

        WHEN jump_ratio > 100
          OR jump_ratio < 0.01
        THEN 'REVIEW'

        ----------------------------------------------------
        -- Mirror pairs
        ----------------------------------------------------

        WHEN anomaly_type IN
        (
            'UP_DOWN_MIRROR',
            'DOWN_UP_MIRROR'
        )
        THEN 'KEEP'

        ELSE 'UNKNOWN'

    END AS final_classification

FROM research.price_phase_shift_anomalies;

------------------------------------------------------------
-- STEP 3 : INDEXES
------------------------------------------------------------

CREATE INDEX idx_classifier_symbol
ON research.corporate_action_classifier(symbol);

CREATE INDEX idx_classifier_final
ON research.corporate_action_classifier(final_classification);

ANALYZE research.corporate_action_classifier;

------------------------------------------------------------
-- STEP 4 : SUMMARY
------------------------------------------------------------

SELECT
    final_classification,
    COUNT(*) AS events
FROM research.corporate_action_classifier
GROUP BY final_classification
ORDER BY final_classification;

------------------------------------------------------------
-- STEP 5 : REVIEW LIST
------------------------------------------------------------

SELECT
    *
FROM research.corporate_action_classifier
WHERE final_classification='REVIEW'
ORDER BY symbol, anomaly_start;

\echo ''
\echo '============================================'
\echo ' Corporate Action Classification Complete'
\echo '============================================'
