-- ============================================================
-- TradingOS Research Data Quality Framework
-- Script : 10_build_corporate_action_windows.sql
--
-- Purpose
--     Build exception windows from corporate_action_classifier
-- ============================================================

\timing on

DROP TABLE IF EXISTS research.corporate_action_windows;

CREATE TABLE research.corporate_action_windows
(
    symbol      text NOT NULL,
    start_date  date NOT NULL,
    end_date    date NOT NULL,
    action      text NOT NULL,
    reason      text,
    source      text,
    created_on  timestamp DEFAULT now(),

    PRIMARY KEY(symbol, start_date, end_date, action)
);

INSERT INTO research.corporate_action_windows
(
    symbol,
    start_date,
    end_date,
    action,
    reason,
    source
)
SELECT
    symbol,
    anomaly_start AS start_date,
    anomaly_end   AS end_date,
    final_classification AS action,

    CASE
        WHEN final_classification='REMOVE'
        THEN 'Verified vendor history anomaly / corrupted price window'

        WHEN final_classification='REVIEW'
        THEN 'Needs manual corporate action or vendor-history review'

        WHEN final_classification='KEEP'
        THEN 'Likely valid corporate action or market-wide adjustment'

        ELSE 'Unclassified discontinuity'
    END AS reason,

    'corporate_action_classifier' AS source

FROM research.corporate_action_classifier
WHERE final_classification IN
(
    'REMOVE',
    'REVIEW',
    'UNKNOWN'
);

CREATE INDEX idx_corp_windows_symbol
ON research.corporate_action_windows(symbol);

CREATE INDEX idx_corp_windows_action
ON research.corporate_action_windows(action);

CREATE INDEX idx_corp_windows_dates
ON research.corporate_action_windows(start_date, end_date);

ANALYZE research.corporate_action_windows;

SELECT
    action,
    COUNT(*) AS windows
FROM research.corporate_action_windows
GROUP BY action
ORDER BY action;

SELECT *
FROM research.corporate_action_windows
ORDER BY action, symbol, start_date;

\echo ''
\echo '============================================'
\echo ' Corporate Action Exception Windows Complete'
\echo '============================================'
