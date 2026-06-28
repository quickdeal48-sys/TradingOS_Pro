-- ============================================================
-- TradingOS Research Pipeline
-- Script : 06_validate_baseline.sql
--
-- Purpose
--     Validate Momentum V2.1 Baseline
--
-- Dataset
--     GOLD_2026_06_25
-- ============================================================

\timing on

\echo ''
\echo '============================================'
\echo ' Baseline Validation'
\echo '============================================'

------------------------------------------------------------
-- 1. DATASET
------------------------------------------------------------

SELECT
    COUNT(*) AS trades,
    COUNT(DISTINCT symbol) AS symbols,
    MIN(trade_date) first_date,
    MAX(trade_date) last_date
FROM research.momentum_walkforward_v2_1;

------------------------------------------------------------
-- 2. AVERAGE RETURNS
------------------------------------------------------------

SELECT

ROUND(AVG(return_1d)::numeric,6) avg_1d,

ROUND(AVG(return_5d)::numeric,6) avg_5d,

ROUND(AVG(return_10d)::numeric,6) avg_10d,

ROUND(AVG(return_20d)::numeric,6) avg_20d

FROM research.momentum_walkforward_v2_1

WHERE return_20d IS NOT NULL;

------------------------------------------------------------
-- 3. MEDIAN RETURNS
------------------------------------------------------------

SELECT

ROUND
(
percentile_cont(0.50)
WITHIN GROUP
(ORDER BY return_1d)::numeric,
6
) median_1d,

ROUND
(
percentile_cont(0.50)
WITHIN GROUP
(ORDER BY return_5d)::numeric,
6
) median_5d,

ROUND
(
percentile_cont(0.50)
WITHIN GROUP
(ORDER BY return_10d)::numeric,
6
) median_10d,

ROUND
(
percentile_cont(0.50)
WITHIN GROUP
(ORDER BY return_20d)::numeric,
6
) median_20d

FROM research.momentum_walkforward_v2_1

WHERE return_20d IS NOT NULL;

------------------------------------------------------------
-- 4. WIN RATE
------------------------------------------------------------

SELECT

ROUND(100*AVG((return_1d>0)::int),2) win_1d,

ROUND(100*AVG((return_5d>0)::int),2) win_5d,

ROUND(100*AVG((return_10d>0)::int),2) win_10d,

ROUND(100*AVG((return_20d>0)::int),2) win_20d

FROM research.momentum_walkforward_v2_1

WHERE return_20d IS NOT NULL;

------------------------------------------------------------
-- 5. YEARLY PERFORMANCE
------------------------------------------------------------

SELECT

EXTRACT(YEAR FROM trade_date) year,

COUNT(*) trades,

ROUND(AVG(return_20d)::numeric,6) avg_return,

ROUND
(
100*AVG((return_20d>0)::int),
2
) win_rate

FROM research.momentum_walkforward_v2_1

WHERE return_20d IS NOT NULL

GROUP BY year

ORDER BY year;

------------------------------------------------------------
-- 6. RANK PERFORMANCE
------------------------------------------------------------

SELECT

momentum_rank,

COUNT(*) trades,

ROUND(AVG(return_20d)::numeric,6) avg_return,

ROUND
(
percentile_cont(0.50)
WITHIN GROUP
(ORDER BY return_20d)::numeric,
6
) median_return,

ROUND
(
100*AVG((return_20d>0)::int),
2
) win_rate

FROM research.momentum_walkforward_v2_1

WHERE return_20d IS NOT NULL

GROUP BY momentum_rank

ORDER BY momentum_rank;

------------------------------------------------------------
-- 7. OUTLIERS
------------------------------------------------------------

SELECT

symbol,

COUNT(*) trades,

ROUND(AVG(return_20d)::numeric,6) avg_return,

MIN(return_20d) worst,

MAX(return_20d) best

FROM research.momentum_walkforward_v2_1

WHERE return_20d IS NOT NULL

GROUP BY symbol

HAVING

MIN(return_20d)<-0.80

OR

MAX(return_20d)>3

ORDER BY worst;

------------------------------------------------------------
-- 8. PIPELINE DECISION
------------------------------------------------------------

SELECT

CASE

WHEN

(
SELECT AVG(return_20d)

FROM research.momentum_walkforward_v2_1

WHERE return_20d IS NOT NULL

)>0

THEN

'BASELINE ACCEPTED'

ELSE

'BASELINE REJECTED'

END AS baseline_status;

\echo ''
\echo '============================================'
\echo ' Baseline Validation Complete'
\echo '============================================'
