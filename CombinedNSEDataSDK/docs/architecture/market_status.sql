-- ============================================================================
-- SDK Information Asset Schema
-- ============================================================================

CREATE SCHEMA IF NOT EXISTS nse_sdk;

SET search_path TO nse_sdk;

-- ============================================================================
-- Information Asset: Market Status
-- ============================================================================

CREATE TABLE IF NOT EXISTS market_status
(
    id BIGSERIAL PRIMARY KEY,

    collected_at_utc TIMESTAMPTZ,

    market TEXT NOT NULL,

    market_index TEXT,

    market_status TEXT,

    market_status_message TEXT,

    trade_date TIMESTAMPTZ,

    last NUMERIC,

    variation NUMERIC,

    percent_change NUMERIC,

    underlying TEXT,

    updated_time TIMESTAMPTZ,

    expiry_date DATE
);

CREATE INDEX IF NOT EXISTS idx_market_status_market
ON market_status(market);

CREATE INDEX IF NOT EXISTS idx_market_status_trade_date
ON market_status(trade_date);

