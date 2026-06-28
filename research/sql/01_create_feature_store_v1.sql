-- ============================================================
-- TradingOS AI Feature Store
-- Script : 01_create_feature_store_v1.sql
-- Version: 1.0
-- ============================================================

\timing on

DROP TABLE IF EXISTS research.feature_store_v1;

CREATE TABLE research.feature_store_v1
(
    ----------------------------------------------------------------
    -- Identity
    ----------------------------------------------------------------
    trade_date              date            NOT NULL,
    symbol                  text            NOT NULL,

    ----------------------------------------------------------------
    -- Classification
    ----------------------------------------------------------------
    isin                    text,
    sector                  text,
    industry                text,
    basic_industry          text,

    ----------------------------------------------------------------
    -- Price
    ----------------------------------------------------------------
    adj_close               numeric,

    ----------------------------------------------------------------
    -- Volume
    ----------------------------------------------------------------
    volume                  bigint,
    avg_volume_20d          numeric,
    relative_volume         numeric,

    ----------------------------------------------------------------
    -- Liquidity
    ----------------------------------------------------------------
    turnover                numeric,
    turnover_percentile     numeric,

    ----------------------------------------------------------------
    -- Momentum
    ----------------------------------------------------------------
    return_20d              numeric,
    return_60d              numeric,

    ----------------------------------------------------------------
    -- Delivery
    ----------------------------------------------------------------
    delivery_qty            bigint,
    delivery_percent        numeric,

    ----------------------------------------------------------------
    -- AI Target
    ----------------------------------------------------------------
    forward_return_20d      numeric,

    PRIMARY KEY
    (
        trade_date,
        symbol
    )
);

CREATE INDEX idx_feature_store_v1_symbol
ON research.feature_store_v1(symbol);

CREATE INDEX idx_feature_store_v1_date
ON research.feature_store_v1(trade_date);

ANALYZE research.feature_store_v1;

\echo ''
\echo '============================================'
\echo ' Feature Store V1 Created'
\echo '============================================'

SELECT
    COUNT(*) AS rows
FROM research.feature_store_v1;
