-- ============================================================
-- TradingOS Research Pipeline
-- Script : 07_validate_outliers.sql
------------------------------------

-- Purpose
--     Validate extreme winners and losers
------------------------------------------

-- Dataset
--     GOLD_2026_06_25
-- ============================================================

\timing on

\echo ''
\echo '============================================'
\echo ' TradingOS Outlier Validation'
\echo '============================================'

---

 -- STEP 1 : SUMMARY

SELECT
COUNT(*) AS total_trades,

```
COUNT(*) FILTER
(
    WHERE return_20d >= 3.00
) AS extreme_winners,

COUNT(*) FILTER
(
    WHERE return_20d <= -0.80
) AS extreme_losers
```

FROM research.momentum_walkforward_v2_1

WHERE return_20d IS NOT NULL;

---

 -- STEP 2 : EXTREME WINNERS

SELECT

trade_date,

symbol,

momentum_rank,

ROUND(return_20d::numeric,6) AS return_20d

FROM research.momentum_walkforward_v2_1

WHERE return_20d >= 3

ORDER BY return_20d DESC;

---

 -- STEP 3 : EXTREME LOSERS

SELECT

trade_date,

symbol,

momentum_rank,

ROUND(return_20d::numeric,6) AS return_20d

FROM research.momentum_walkforward_v2_1

WHERE return_20d <= -0.80

ORDER BY return_20d;

---

 -- STEP 4 : SYMBOL SUMMARY

SELECT

symbol,

COUNT(*) AS occurrences,

ROUND(AVG(return_20d)::numeric,6) AS avg_return,

ROUND(MIN(return_20d)::numeric,6) AS worst_return,

ROUND(MAX(return_20d)::numeric,6) AS best_return

FROM research.momentum_walkforward_v2_1

WHERE

return_20d >= 3

OR

return_20d <= -0.80

GROUP BY symbol

ORDER BY occurrences DESC,
symbol;

---

 -- STEP 5 : YEARLY OUTLIERS

SELECT

EXTRACT(YEAR FROM trade_date)::int AS trade_year,

COUNT(*) FILTER
(
WHERE return_20d >= 3
) AS winners,

COUNT(*) FILTER
(
WHERE return_20d <= -0.80
) AS losers

FROM research.momentum_walkforward_v2_1

WHERE return_20d IS NOT NULL

GROUP BY EXTRACT(YEAR FROM trade_date)::int

ORDER BY trade_year;

---

 -- STEP 6 : OUTLIER CONTRIBUTION

SELECT

ROUND
(
100.0 *
COUNT(*) FILTER
(
WHERE return_20d >= 3
)
/COUNT(*),
4
) AS pct_extreme_winners,

ROUND
(
100.0 *
COUNT(*) FILTER
(
WHERE return_20d <= -0.80
)
/COUNT(*),
4
) AS pct_extreme_losers

FROM research.momentum_walkforward_v2_1

WHERE return_20d IS NOT NULL;

---

 -- STEP 7 : PIPELINE DECISION

SELECT

CASE

WHEN
(
SELECT COUNT(*)
FROM research.momentum_walkforward_v2_1
WHERE return_20d <= -0.80
) < 500

THEN
'OUTLIER PROFILE ACCEPTABLE'

ELSE
'REVIEW OUTLIERS'

END AS outlier_status;

\echo ''
\echo '============================================'
\echo ' Outlier Validation Complete'
\echo '============================================'
