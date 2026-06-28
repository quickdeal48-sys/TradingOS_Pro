-- ============================================================
-- TradingOS AI Feature Store
-- Script : 02_populate_feature_store_v1.sql
-- Version: 1.0
--
-- Initial Population
-- ============================================================

\timing on

TRUNCATE TABLE research.feature_store_v1;

INSERT INTO research.feature_store_v1
(
    trade_date,
    symbol,
    isin,
    sector,
    industry,
    basic_industry,

    adj_close,

    volume,
    avg_volume_20d,
    relative_volume,

    turnover,
    turnover_percentile,

    return_20d,
    return_60d,

    delivery_qty,
    delivery_percent,

    forward_return_20d
)

WITH base AS
(
    SELECT

        e.trade_date,
        e.symbol,

        u.isin,
        u.sector,
        u.industry,
        u.basic_industry,

        e.adj_close,
        e.volume,

        AVG(e.volume) OVER
        (
            PARTITION BY e.symbol
            ORDER BY e.trade_date
            ROWS BETWEEN 20 PRECEDING AND 1 PRECEDING
        ) AS avg_volume_20d,

        e.adj_close * e.volume AS turnover,

        d.median_turnover,

        LAG(e.adj_close,20) OVER
        (
            PARTITION BY e.symbol
            ORDER BY e.trade_date
        ) AS close_20d,

        LAG(e.adj_close,60) OVER
        (
            PARTITION BY e.symbol
            ORDER BY e.trade_date
        ) AS close_60d,

        LEAD(e.adj_close,20) OVER
        (
            PARTITION BY e.symbol
            ORDER BY e.trade_date
        ) AS future_close

    FROM research.equity_adj_eod_v2_clean e

    LEFT JOIN research.universe_master u
           ON e.symbol=u.symbol

    LEFT JOIN research.daily_turnover_percentiles d
           ON e.trade_date=d.trade_date
)

SELECT

    trade_date,
    symbol,

    isin,
    sector,
    industry,
    basic_industry,

    adj_close,

    volume,

    avg_volume_20d,

    CASE
        WHEN avg_volume_20d>0
        THEN volume/avg_volume_20d
    END,

    turnover,

    CASE
        WHEN median_turnover>0
        THEN turnover/median_turnover
    END,

    CASE
        WHEN close_20d>0
        THEN adj_close/close_20d-1
    END,

    CASE
        WHEN close_60d>0
        THEN adj_close/close_60d-1
    END,

    NULL::bigint,

    NULL::numeric,

    CASE
        WHEN future_close>0
        THEN future_close/adj_close-1
    END

FROM base;

ANALYZE research.feature_store_v1;

SELECT
    COUNT(*) rows,
    COUNT(DISTINCT symbol) symbols,
    MIN(trade_date) first_date,
    MAX(trade_date) last_date
FROM research.feature_store_v1;
