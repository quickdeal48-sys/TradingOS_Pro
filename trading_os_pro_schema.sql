-- =========================================================
-- TradingOS_Pro Schema Deployment
-- Generated from TRADINGOS_PRO_SCHEMA_MAP_v2.md
-- Schema: trading_os_pro
-- =========================================================

CREATE SCHEMA IF NOT EXISTS trading_os_pro;
-- =========================================================
-- MARKET DATA LAYER
-- =========================================================

CREATE TABLE IF NOT EXISTS trading_os_pro.instrument_master (
instrument_key TEXT PRIMARY KEY,
symbol TEXT,
name TEXT
);

CREATE TABLE IF NOT EXISTS trading_os_pro.ohlc_1m (
instrument_key TEXT NOT NULL,
ts TIMESTAMP NOT NULL,

open NUMERIC,
high NUMERIC,
low NUMERIC,
close NUMERIC,

volume NUMERIC,

PRIMARY KEY (instrument_key, ts)

);

CREATE INDEX IF NOT EXISTS idx_ohlc_1m_ts
ON trading_os_pro.ohlc_1m(ts);

CREATE INDEX IF NOT EXISTS idx_ohlc_1m_instrument
ON trading_os_pro.ohlc_1m(instrument_key);

CREATE TABLE IF NOT EXISTS trading_os_pro.dhan_quote_state (
instrument_key TEXT PRIMARY KEY,

ltp NUMERIC,
ltq NUMERIC,

open NUMERIC,
high NUMERIC,
low NUMERIC,
close NUMERIC,

volume NUMERIC,

updated_at TIMESTAMP DEFAULT NOW()

);

CREATE TABLE IF NOT EXISTS trading_os_pro.ohlc_1m_replay (
instrument_key TEXT NOT NULL,
ts TIMESTAMP NOT NULL,

open NUMERIC,
high NUMERIC,
low NUMERIC,
close NUMERIC,

volume NUMERIC,

PRIMARY KEY (instrument_key, ts)

);

CREATE INDEX IF NOT EXISTS idx_ohlc_1m_replay_ts
ON trading_os_pro.ohlc_1m_replay(ts);

CREATE INDEX IF NOT EXISTS idx_ohlc_1m_replay_instrument
ON trading_os_pro.ohlc_1m_replay(instrument_key);
-- =========================================================
-- FEATURE LAYER
-- =========================================================

CREATE TABLE IF NOT EXISTS trading_os_pro.feature_intraday (
instrument_key TEXT NOT NULL,
ts TIMESTAMP NOT NULL,

price NUMERIC,

rsi NUMERIC,
vwap NUMERIC,

avg_volume NUMERIC,
volume NUMERIC,

PRIMARY KEY (instrument_key, ts)

);

CREATE INDEX IF NOT EXISTS idx_feature_intraday_ts
ON trading_os_pro.feature_intraday(ts);

CREATE INDEX IF NOT EXISTS idx_feature_intraday_instrument
ON trading_os_pro.feature_intraday(instrument_key);

CREATE TABLE IF NOT EXISTS trading_os_pro.ml_features (
id BIGSERIAL PRIMARY KEY,

symbol TEXT NOT NULL,
signal_ts TIMESTAMPTZ NOT NULL,

balance_bars INTEGER,
expansion_ratio DOUBLE PRECISION,
volume_burst DOUBLE PRECISION,
close_position DOUBLE PRECISION,
r_value DOUBLE PRECISION,

balance_bucket INTEGER,
expansion_bucket INTEGER,
hour_ist INTEGER,

label_2r INTEGER,
r_multiple DOUBLE PRECISION,

source TEXT DEFAULT 'ep_ml_features_csv',

loaded_at TIMESTAMPTZ DEFAULT NOW()

);

CREATE INDEX IF NOT EXISTS idx_ml_features_symbol_ts
ON trading_os_pro.ml_features(symbol, signal_ts);

CREATE INDEX IF NOT EXISTS idx_ml_features_label
ON trading_os_pro.ml_features(label_2r);

CREATE INDEX IF NOT EXISTS idx_ml_features_r_multiple
ON trading_os_pro.ml_features(r_multiple);
-- =========================================================
-- SIGNAL LAYER
-- =========================================================

CREATE TABLE IF NOT EXISTS trading_os_pro.signals (
instrument_key TEXT NOT NULL,
ts TIMESTAMP NOT NULL,

signal TEXT,
direction TEXT,

strength NUMERIC,
score NUMERIC,

price NUMERIC,

created_at TIMESTAMP DEFAULT NOW(),

PRIMARY KEY (instrument_key, ts)

);

CREATE INDEX IF NOT EXISTS idx_signals_ts
ON trading_os_pro.signals(ts);

CREATE INDEX IF NOT EXISTS idx_signals_direction
ON trading_os_pro.signals(direction);

CREATE TABLE IF NOT EXISTS trading_os_pro.signal_scores (
instrument_key TEXT NOT NULL,
ts TIMESTAMP NOT NULL,

final_score NUMERIC,
rank INTEGER,

PRIMARY KEY (instrument_key, ts)

);

CREATE INDEX IF NOT EXISTS idx_signal_scores_rank
ON trading_os_pro.signal_scores(rank);

CREATE TABLE IF NOT EXISTS trading_os_pro.trade_signals (
id BIGSERIAL PRIMARY KEY,

instrument_key TEXT NOT NULL,
ts TIMESTAMP NOT NULL,

signal TEXT NOT NULL,

entry NUMERIC,
stop_loss NUMERIC,
target NUMERIC,

qty INTEGER,

confidence NUMERIC,

rank INTEGER,
final_score NUMERIC,

reason TEXT,

created_at TIMESTAMP DEFAULT NOW()

);

CREATE INDEX IF NOT EXISTS idx_trade_signals_ts
ON trading_os_pro.trade_signals(ts DESC);

CREATE INDEX IF NOT EXISTS idx_trade_signals_key_ts
ON trading_os_pro.trade_signals(instrument_key, ts DESC);
-- =========================================================
-- ORDERFLOW LAYER
-- =========================================================

CREATE TABLE IF NOT EXISTS trading_os_pro.orderflow_1m (
instrument_key TEXT NOT NULL,
ts TIMESTAMP NOT NULL,

open NUMERIC,
high NUMERIC,
low NUMERIC,
close NUMERIC,

volume NUMERIC,

buy_volume NUMERIC,
sell_volume NUMERIC,

delta NUMERIC,
cumulative_delta NUMERIC,

volume_avg NUMERIC,
volume_ratio NUMERIC,

imbalance_ratio NUMERIC,

price_change_pct NUMERIC,
candle_range_pct NUMERIC,
body_pct NUMERIC,

absorption_score NUMERIC,
exhaustion_score NUMERIC,
imbalance_score NUMERIC,
breakout_score NUMERIC,

orderflow_score NUMERIC,
orderflow_label TEXT,

created_at TIMESTAMP DEFAULT NOW(),

PRIMARY KEY (instrument_key, ts)

);

CREATE TABLE IF NOT EXISTS trading_os_pro.orderflow_signals (
id BIGSERIAL PRIMARY KEY,

instrument_key TEXT NOT NULL,
ts TIMESTAMP NOT NULL,

signal_type TEXT,

orderflow_score NUMERIC,
delta NUMERIC,
imbalance_ratio NUMERIC,
volume_ratio NUMERIC,

close NUMERIC,

reason TEXT,

created_at TIMESTAMP DEFAULT NOW(),

UNIQUE (instrument_key, ts, signal_type)

);

-- =========================================================
-- ADVANCED ORDERFLOW ANALYTICS LAYER
-- =========================================================

CREATE TABLE IF NOT EXISTS trading_os_pro.orderflow_signals_depth30 (
instrument_key TEXT PRIMARY KEY,

ts TIMESTAMP NOT NULL,
ltp REAL,

bid_qty_5 BIGINT,
ask_qty_5 BIGINT,

bid_qty_10 BIGINT,
ask_qty_10 BIGINT,

bid_qty_30 BIGINT,
ask_qty_30 BIGINT,

imbalance_5 REAL,
imbalance_10 REAL,
imbalance_30 REAL,

pressure_score REAL,

signal TEXT,

updated_at TIMESTAMP DEFAULT NOW()

);

CREATE TABLE IF NOT EXISTS trading_os_pro.absorption_signals_depth30 (
instrument_key TEXT PRIMARY KEY,
ts TIMESTAMP,
signal TEXT,
score REAL,
updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS trading_os_pro.spoof_signals_depth30 (
instrument_key TEXT PRIMARY KEY,
ts TIMESTAMP,
signal TEXT,
score REAL,
updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS trading_os_pro.stacked_liquidity_signals_depth30 (
instrument_key TEXT PRIMARY KEY,
ts TIMESTAMP,
signal TEXT,
score REAL,
updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS trading_os_pro.orderflow_fusion_signals (
instrument_key TEXT PRIMARY KEY,

ts TIMESTAMP,

absorption_signal TEXT,
spoof_signal TEXT,
liquidity_signal TEXT,
imbalance_signal TEXT,

fusion_score REAL,

final_signal TEXT,

updated_at TIMESTAMP DEFAULT NOW()

);
-- =========================================================
-- EXECUTION LAYER
-- =========================================================

CREATE TABLE IF NOT EXISTS trading_os_pro.orders (
id BIGSERIAL PRIMARY KEY,

instrument_key TEXT NOT NULL,

side TEXT,
price NUMERIC,

qty INTEGER,

status TEXT,

stop_loss NUMERIC,
target_price NUMERIC,

ts TIMESTAMP DEFAULT NOW()

);

CREATE INDEX IF NOT EXISTS idx_orders_instrument
ON trading_os_pro.orders(instrument_key);

CREATE INDEX IF NOT EXISTS idx_orders_ts
ON trading_os_pro.orders(ts);

---

CREATE TABLE IF NOT EXISTS trading_os_pro.positions (
instrument_key TEXT PRIMARY KEY,

side TEXT,

avg_price NUMERIC,

qty INTEGER,

stop_loss NUMERIC,
target_price NUMERIC,

last_update TIMESTAMP DEFAULT NOW()

);

CREATE INDEX IF NOT EXISTS idx_positions_side
ON trading_os_pro.positions(side);

---

CREATE TABLE IF NOT EXISTS trading_os_pro.trade_cooldown (
instrument_key TEXT PRIMARY KEY,

last_trade_ts TIMESTAMP NOT NULL

);

---

CREATE TABLE IF NOT EXISTS trading_os_pro.trade_outcomes (
id BIGSERIAL PRIMARY KEY,

instrument_key TEXT,

symbol TEXT,
name TEXT,

side TEXT,

qty INTEGER,

entry_price NUMERIC,
exit_price NUMERIC,

pnl NUMERIC,
pnl_pct NUMERIC,

exit_reason TEXT,

entry_ts TIMESTAMP,
exit_ts TIMESTAMP,

created_at TIMESTAMP DEFAULT NOW()

);

CREATE INDEX IF NOT EXISTS idx_trade_outcomes_symbol
ON trading_os_pro.trade_outcomes(symbol);

CREATE INDEX IF NOT EXISTS idx_trade_outcomes_instrument
ON trading_os_pro.trade_outcomes(instrument_key);

CREATE INDEX IF NOT EXISTS idx_trade_outcomes_created
ON trading_os_pro.trade_outcomes(created_at);

CREATE INDEX IF NOT EXISTS idx_trade_outcomes_pnl
ON trading_os_pro.trade_outcomes(pnl);
-- =========================================================
-- LEARNING LAYER
-- =========================================================

CREATE TABLE IF NOT EXISTS trading_os_pro.strategy_config (
id BIGSERIAL PRIMARY KEY,

min_score NUMERIC,

blocked_symbols TEXT[],

created_at TIMESTAMP DEFAULT NOW()

);

CREATE INDEX IF NOT EXISTS idx_strategy_config_created
ON trading_os_pro.strategy_config(created_at);

---

-- ML FEATURES
-- (Already created in Feature Layer)
-- Referenced here for architecture completeness.

---
-- =========================================================
-- ALPHA LAYER
-- =========================================================

CREATE TABLE IF NOT EXISTS trading_os_pro.alpha_signals_daily (
ts DATE NOT NULL,
symbol TEXT NOT NULL,

alpha_002 DOUBLE PRECISION,
alpha_005 DOUBLE PRECISION,
alpha_007 DOUBLE PRECISION,
alpha_009 DOUBLE PRECISION,
alpha_012 DOUBLE PRECISION,

alpha_021 DOUBLE PRECISION,
alpha_025 DOUBLE PRECISION,
alpha_028 DOUBLE PRECISION,
alpha_031 DOUBLE PRECISION,
alpha_034 DOUBLE PRECISION,

alpha_038 DOUBLE PRECISION,
alpha_041 DOUBLE PRECISION,
alpha_042 DOUBLE PRECISION,
alpha_043 DOUBLE PRECISION,
alpha_046 DOUBLE PRECISION,

alpha_049 DOUBLE PRECISION,
alpha_051 DOUBLE PRECISION,
alpha_052 DOUBLE PRECISION,
alpha_053 DOUBLE PRECISION,
alpha_101 DOUBLE PRECISION,

mega_alpha DOUBLE PRECISION,

PRIMARY KEY (ts, symbol)

);

CREATE INDEX IF NOT EXISTS idx_alpha_signals_symbol
ON trading_os_pro.alpha_signals_daily(symbol);

CREATE INDEX IF NOT EXISTS idx_alpha_signals_ts
ON trading_os_pro.alpha_signals_daily(ts);

-- =========================================================
-- END OF TRADINGOS_PRO SCHEMA
-- =========================================================
