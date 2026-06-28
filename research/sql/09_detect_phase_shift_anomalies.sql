-- ============================================================
-- TradingOS Research Pipeline
-- Script : 09_detect_phase_shift_anomalies.sql
-- Purpose: Detect mirror-image adjustment phase-shift anomalies
-- ============================================================

\timing on

DROP TABLE IF EXISTS research.price_phase_shift_anomalies;

CREATE TABLE research.price_phase_shift_anomalies AS
WITH x AS
(
    SELECT
        symbol,
        trade_date,
        previous_adj_close,
        adj_close,
        jump_ratio,
        classification,

        LEAD(trade_date) OVER
        (
            PARTITION BY symbol
            ORDER BY trade_date
        ) AS next_date,

        LEAD(jump_ratio) OVER
        (
            PARTITION BY symbol
            ORDER BY trade_date
        ) AS next_jump_ratio,

        LEAD(classification) OVER
        (
            PARTITION BY symbol
            ORDER BY trade_date
        ) AS next_classification

    FROM research.price_discontinuity_audit
    WHERE classification IN
    (
        'UPWARD_DISCONTINUITY',
        'DOWNWARD_DISCONTINUITY'
    )
)

SELECT
    symbol,
    trade_date AS anomaly_start,
    next_date AS anomaly_end,
    jump_ratio,
    next_jump_ratio,
    classification,
    next_classification,
    CASE
        WHEN classification='UPWARD_DISCONTINUITY'
         AND next_classification='DOWNWARD_DISCONTINUITY'
         AND ABS((jump_ratio * next_jump_ratio) - 1) < 0.05
        THEN 'UP_DOWN_MIRROR'

        WHEN classification='DOWNWARD_DISCONTINUITY'
         AND next_classification='UPWARD_DISCONTINUITY'
         AND ABS((jump_ratio * next_jump_ratio) - 1) < 0.05
        THEN 'DOWN_UP_MIRROR'

        ELSE 'NON_MIRROR'
    END AS anomaly_type
FROM x
WHERE next_classification IS NOT NULL;

CREATE INDEX idx_phase_shift_symbol
ON research.price_phase_shift_anomalies(symbol);

CREATE INDEX idx_phase_shift_type
ON research.price_phase_shift_anomalies(anomaly_type);

ANALYZE research.price_phase_shift_anomalies;

SELECT
    anomaly_type,
    COUNT(*) AS events
FROM research.price_phase_shift_anomalies
GROUP BY anomaly_type
ORDER BY events DESC;

SELECT *
FROM research.price_phase_shift_anomalies
WHERE anomaly_type <> 'NON_MIRROR'
ORDER BY ABS((jump_ratio * next_jump_ratio) - 1)
LIMIT 100;

\echo ''
\echo '============================================'
\echo ' Phase Shift Anomaly Detection Complete'
\echo '============================================'
