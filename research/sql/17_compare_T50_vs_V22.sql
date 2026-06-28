-- ============================================================
-- TradingOS AI Research
-- Script : 17_compare_T50_vs_V22.sql
-- Purpose: Compare V2.2 vs T50
-- ============================================================

\timing on

\echo ''
\echo '============================================'
\echo ' Compare V2.2 vs T50'
\echo '============================================'

WITH comparison AS
(
    SELECT
        'V2.2' AS version,
        momentum_rank,
        return_20d
    FROM research.momentum_walkforward_v2_2

    UNION ALL

    SELECT
        'T50' AS version,
        momentum_rank,
        return_20d
    FROM research.momentum_walkforward_T50
)

SELECT
    version,

    CASE
        WHEN momentum_rank <= 1 THEN 'Top 1'
        WHEN momentum_rank <= 3 THEN 'Top 3'
        WHEN momentum_rank <= 5 THEN 'Top 5'
        WHEN momentum_rank <= 10 THEN 'Top 10'
        WHEN momentum_rank <= 20 THEN 'Top 20'
    END AS portfolio,

    COUNT(*) AS trades,

    ROUND(AVG(return_20d)::numeric,6) AS avg_return_20d,

    ROUND(
        100.0 *
        AVG(
            CASE
                WHEN return_20d > 0 THEN 1
                ELSE 0
            END
        )::numeric,
        2
    ) AS win_rate

FROM comparison

WHERE momentum_rank <= 20

GROUP BY
    version,
    CASE
        WHEN momentum_rank <= 1 THEN 'Top 1'
        WHEN momentum_rank <= 3 THEN 'Top 3'
        WHEN momentum_rank <= 5 THEN 'Top 5'
        WHEN momentum_rank <= 10 THEN 'Top 10'
        WHEN momentum_rank <= 20 THEN 'Top 20'
    END

ORDER BY
    version,
    MIN(momentum_rank);

\echo ''
\echo '============================================'
\echo ' Winner'
\echo '============================================'

SELECT

'Top 1' AS portfolio,

ROUND(
(
(
SELECT AVG(return_20d)
FROM research.momentum_walkforward_T50
WHERE momentum_rank = 1
)
-
(
SELECT AVG(return_20d)
FROM research.momentum_walkforward_v2_2
WHERE momentum_rank = 1
)
)::numeric,
6
)

\echo ''
\echo '============================================'
\echo ' Comparison Complete'
\echo '============================================'
