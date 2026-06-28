\timing on

\echo ''
\echo '============================================'
\echo ' Compare V2.0 vs V2.2 Top Rank Performance'
\echo '============================================'

------------------------------------------------------------
-- V2.0
------------------------------------------------------------

SELECT
    'V2.0' AS version,
    'Top 1' AS portfolio,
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
FROM research.momentum_walkforward_v2_1
WHERE momentum_rank = 1

UNION ALL

SELECT
    'V2.0',
    'Top 3',
    COUNT(*),
    ROUND(AVG(return_20d)::numeric,6),
    ROUND(
        100.0 *
        AVG((return_20d > 0)::int)::numeric,
        2
    )
FROM research.momentum_walkforward_v2_1
WHERE momentum_rank <= 3

UNION ALL

SELECT
    'V2.0',
    'Top 5',
    COUNT(*),
    ROUND(AVG(return_20d)::numeric,6),
    ROUND(
        100.0 *
        AVG((return_20d > 0)::int)::numeric,
        2
    )
FROM research.momentum_walkforward_v2_1
WHERE momentum_rank <= 5

UNION ALL

SELECT
    'V2.0',
    'Top 10',
    COUNT(*),
    ROUND(AVG(return_20d)::numeric,6),
    ROUND(
        100.0 *
        AVG((return_20d > 0)::int)::numeric,
        2
    )
FROM research.momentum_walkforward_v2_1
WHERE momentum_rank <= 10

UNION ALL

SELECT
    'V2.0',
    'Top 20',
    COUNT(*),
    ROUND(AVG(return_20d)::numeric,6),
    ROUND(
        100.0 *
        AVG((return_20d > 0)::int)::numeric,
        2
    )
FROM research.momentum_walkforward_v2_1
WHERE momentum_rank <= 20

UNION ALL

------------------------------------------------------------
-- V2.2
------------------------------------------------------------

SELECT
    'V2.2',
    'Top 1',
    COUNT(*),
    ROUND(AVG(return_20d)::numeric,6),
    ROUND(
        100.0 *
        AVG((return_20d > 0)::int)::numeric,
        2
    )
FROM research.momentum_walkforward_v2_2
WHERE momentum_rank = 1

UNION ALL

SELECT
    'V2.2',
    'Top 3',
    COUNT(*),
    ROUND(AVG(return_20d)::numeric,6),
    ROUND(
        100.0 *
        AVG((return_20d > 0)::int)::numeric,
        2
    )
FROM research.momentum_walkforward_v2_2
WHERE momentum_rank <= 3

UNION ALL

SELECT
    'V2.2',
    'Top 5',
    COUNT(*),
    ROUND(AVG(return_20d)::numeric,6),
    ROUND(
        100.0 *
        AVG((return_20d > 0)::int)::numeric,
        2
    )
FROM research.momentum_walkforward_v2_2
WHERE momentum_rank <= 5

UNION ALL

SELECT
    'V2.2',
    'Top 10',
    COUNT(*),
    ROUND(AVG(return_20d)::numeric,6),
    ROUND(
        100.0 *
        AVG((return_20d > 0)::int)::numeric,
        2
    )
FROM research.momentum_walkforward_v2_2
WHERE momentum_rank <= 10

UNION ALL

SELECT
    'V2.2',
    'Top 20',
    COUNT(*),
    ROUND(AVG(return_20d)::numeric,6),
    ROUND(
        100.0 *
        AVG((return_20d > 0)::int)::numeric,
        2
    )
FROM research.momentum_walkforward_v2_2
WHERE momentum_rank <= 20

ORDER BY
    version,
    portfolio;

\echo ''
\echo '============================================'
\echo ' Comparison Complete'
\echo '============================================'
