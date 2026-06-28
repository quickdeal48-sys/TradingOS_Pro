-- ==========================================================
-- TradingOS Research Data Quality Framework
--
-- 11_merge_corporate_action_windows.sql
--
-- Merge overlapping / adjacent exception windows
-- ==========================================================

\timing on

DROP TABLE IF EXISTS research.corporate_action_windows_merged;

CREATE TABLE research.corporate_action_windows_merged AS

WITH ordered AS
(
    SELECT
        *,
        LAG(end_date) OVER
        (
            PARTITION BY symbol, action
            ORDER BY start_date
        ) AS previous_end
    FROM research.corporate_action_windows
),

groups AS
(
    SELECT
        *,

        SUM
        (
            CASE

                WHEN previous_end IS NULL THEN 1

                WHEN start_date <= previous_end + INTERVAL '1 day'
                THEN 0

                ELSE 1

            END

        ) OVER
        (
            PARTITION BY symbol, action
            ORDER BY start_date
        ) AS grp

    FROM ordered
)

SELECT

    symbol,

    MIN(start_date) AS start_date,

    MAX(end_date) AS end_date,

    action,

    MIN(reason) AS reason,

    MIN(source) AS source,

    MIN(created_on) AS created_on

FROM groups

GROUP BY

    symbol,
    action,
    grp;

ALTER TABLE research.corporate_action_windows_merged
ADD PRIMARY KEY
(
    symbol,
    start_date,
    end_date,
    action
);

CREATE INDEX idx_cawm_symbol
ON research.corporate_action_windows_merged(symbol);

CREATE INDEX idx_cawm_action
ON research.corporate_action_windows_merged(action);

ANALYZE research.corporate_action_windows_merged;

SELECT
    action,
    COUNT(*) AS merged_windows
FROM research.corporate_action_windows_merged
GROUP BY action
ORDER BY action;

SELECT *
FROM research.corporate_action_windows_merged
ORDER BY action,symbol,start_date;

\echo ''
\echo '============================================='
\echo ' Window Merge Complete'
\echo '============================================='
