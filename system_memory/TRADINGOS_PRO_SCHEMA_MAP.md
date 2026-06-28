c# TRADINGOS_PRO_SCHEMA_MAP.md

## Status Legend

* EXISTS = Table exists in PostgreSQL
* DDL_FOUND = CREATE TABLE found in code
* MISSING_DDL = Referenced in code but DDL not found
* UNKNOWN = Requires investigation

---

# Market Data Layer

| Table              | Exists | DDL                           | Producer          | Consumers          |
| ------------------ | ------ | ----------------------------- | ----------------- | ------------------ |
| upstox_ltpc_state  | YES    | Existing                      | Upstox WS         | Signals, Orderflow |
| orderbook_depth_30 | YES    | create_orderbook_depth_30.sql | Upstox Depth WS   | Signals, Orderflow |
| ohlc_1m            | NO     | dhan_ws_engine.py             | Dhan WS           | Feature Engine     |
| dhan_quote_state   | NO     | dhan_ws_engine.py             | Dhan WS           | Multiple           |
| ohlc_1m_replay     | NO     | REFERENCED                    | Replay Engine     | Feature Engine     |
| instrument_master  | NO     | REFERENCED                    | Instrument Loader | Multiple           |

### ohlc_1m

Status:
DDL_FOUND

Source:
ingestion/dhan_ws_engine.py

Columns:

* instrument_key
* ts
* open
* high
* low
* close
* volume

Primary Key:
(instrument_key, ts)

Producer:
Dhan WebSocket Engine

Consumers:

* feature_intraday
* orderflow_engine
* replay_engine

---

### dhan_quote_state

Status:
DDL_FOUND

Source:
ingestion/dhan_ws_engine.py

Producer:
Dhan WebSocket Engine

Purpose:
Latest quote cache table.

---

### ohlc_1m_replay

Status:
REFERENCED

Source:
ingestion/replay_engine.py

Purpose:
Replay copy of ohlc_1m used for backtesting and simulation mode.

Columns:

- instrument_key TEXT
- ts TIMESTAMP
- open NUMERIC
- high NUMERIC
- low NUMERIC
- close NUMERIC
- volume NUMERIC

Observed Insert:

INSERT INTO trading_os_pro.ohlc_1m_replay
(instrument_key, ts, open, high, low, close, volume)

Notes:

- Populated from trading_os_pro.ohlc_1m
- Used by feature_intraday.py when MODE != LIVE
- Likely primary key:
  (instrument_key, ts)

---

### instrument_master

#### Table: trading_os_pro.instrument_master

Source:
clean_and_load_dhan_master.py

Purpose:
Master symbol mapping table for TradingOS_Pro.

Columns confirmed:

* instrument_key TEXT
* symbol TEXT
* name TEXT

Observed Insert:

INSERT INTO trading_os_pro.instrument_master
(instrument_key, symbol, name)

Observed Constraint:

ON CONFLICT (instrument_key) DO NOTHING

Likely Primary Key:

PRIMARY KEY (instrument_key)

Data Source:

dhan_nse_eq_master.csv

Example instrument_key format:

DHAN|123456

---

# Feature Layer

| Table            | Exists | DDL                            | Producer            | Consumers                    |
| ---------------- | ------ | ------------------------------ | ------------------- | ---------------------------- |
| feature_intraday | NO     | MISSING_DDL                    | feature_intraday.py | ML Ranking, Risk, Strategies |
| ml_features      | NO     | create_ml_features_table.sql ? | ML Pipeline         | ML Models                    |

Expected Columns:

* instrument_key
* ts
* price
* volume
* rsi
* vwap
* avg_volume

Verification Required:
feature_intraday.py vs ml_rank_signals.py column mismatch.
### feature_intraday

Status:
MISSING_DDL

DDL Source:
Not found in repository (reconstructed from producers and consumers)

Producer:

* features/feature_intraday.py
* features/feature_intraday_backfill.py

Consumers:

* intelligence/ml_rank_signals.py
* learning/train_win_model.py
* execution/order_router.py
* portfolio/risk_engine.py
* strategies/breakout.py

Expected Columns:

| Column         | Type      |
| -------------- | --------- |
| instrument_key | TEXT      |
| ts             | TIMESTAMP |
| price          | NUMERIC   |
| rsi            | NUMERIC   |
| vwap           | NUMERIC   |
| avg_volume     | NUMERIC   |
| volume         | NUMERIC   |

Primary Key:

(instrument_key, ts)

Reads:

trading_os_pro.ohlc_1m

Writes:

trading_os_pro.feature_intraday

Purpose:

Stores derived intraday features used by:

* Ranking engines
* Machine learning models
* Strategy engines
* Risk management

Notes:

Live feature engine and backfill engine are inconsistent.

Live engine writes:

* price
* rsi
* vwap
* avg_volume

Backfill engine writes:

* price
* rsi
* vwap
* avg_volume
* volume

Consumers require volume.

Final schema should include volume.
### ml_features

Status:
DDL_FOUND

DDL Source:
create_ml_features_table.sql

Producer:
ML Feature Generation Pipeline

Consumers:

* ML Training
* ML Evaluation
* Future ML Ranking Models

Table:

trading_os_pro.ml_features

Columns:

| Column           | Type             | Notes                       |
| ---------------- | ---------------- | --------------------------- |
| id               | BIGSERIAL        | Primary Key                 |
| symbol           | TEXT             | Stock Symbol                |
| signal_ts        | TIMESTAMPTZ      | Signal Timestamp            |
| balance_bars     | INTEGER          | Balance Structure Feature   |
| expansion_ratio  | DOUBLE PRECISION | Expansion Feature           |
| volume_burst     | DOUBLE PRECISION | Volume Spike Feature        |
| close_position   | DOUBLE PRECISION | Candle Close Location       |
| r_value          | DOUBLE PRECISION | Risk Multiple Input         |
| balance_bucket   | INTEGER          | Bucketized Feature          |
| expansion_bucket | INTEGER          | Bucketized Feature          |
| hour_ist         | INTEGER          | Hour Feature                |
| label_2r         | INTEGER          | ML Target Label             |
| r_multiple       | DOUBLE PRECISION | Outcome Metric              |
| source           | TEXT             | Default: ep_ml_features_csv |
| loaded_at        | TIMESTAMPTZ      | Load Timestamp              |

Primary Key:

(id)

Indexes:

idx_ml_features_symbol_ts
(symbol, signal_ts)

idx_ml_features_label
(label_2r)

idx_ml_features_r_multiple
(r_multiple)

Purpose:

Stores machine-learning training examples and labels.

This is a historical training dataset rather than a live trading table.

Notes:

Appears to be related to:

* Pattern recognition
* Expansion / Balance analysis
* Risk-reward outcome modelling

---

# Signal Layer

| Table               | Exists | DDL                 | Producer           | Consumers      |
| ------------------- | ------ | ------------------- | ------------------ | -------------- |
| signals             | NO     | UNKNOWN             | Signal Engine      | ML Ranking     |
| signal_scores       | NO     | rank_signals_pro.py | ML Ranking         | Signal Builder |
| alpha_signals_daily | NO     | UNKNOWN             | Daily Alpha Engine | Ranking        |
### signal_scores

### signals

Status:
PARTIALLY_RECOVERED

Exists:
NO

DDL:
Recovered from producers + consumers

Producers:

* signals/ohlc_signal_engine.py
* strategies/breakout.py

Consumers:

* intelligence/ml_rank_signals.py
* execution/order_router.py
* execution/paper_executor.py

Observed Columns:

* instrument_key
* ts
* signal
* direction
* strength
* score
* price
* created_at

Likely Primary Key:

(instrument_key, ts)

Likely Canonical DDL:

```sql
CREATE TABLE trading_os_pro.signals (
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
```

Notes:

Schema conflict exists.

Legacy producer:
ohlc_signal_engine.py

Uses:

* signal
* strength
* price

Newer producer:
breakout.py

Uses:

* direction
* score

Paper executor currently expects both styles.

Action:

Before deployment choose ONE canonical format.

Recommended:

* direction
* score

Retain signal/strength only for backward compatibility or migration.

---

# Orderflow Layer

| Table                             | Exists | DDL                         | Producer          | Consumers |
| --------------------------------- | ------ | --------------------------- | ----------------- | --------- |
| orderflow_1m                      | NO     | orderflow_engine.py         | Orderflow Engine  | Execution |
| orderflow_signals                 | NO     | orderflow_engine.py         | Orderflow Engine  | Execution |
| orderflow_fusion_signals          | NO     | orderflow_fusion_engine.py  | Fusion Engine     | Execution |
| absorption_signals_depth30        | NO     | absorption_detector.py      | Absorption Engine | Fusion    |
| spoof_signals_depth30             | NO     | spoof_detector.py           | Spoof Engine      | Fusion    |
| stacked_liquidity_signals_depth30 | NO     | stacked_liquidity_engine.py | Liquidity Engine  | Fusion    |
| orderflow_signals_depth30         | NO     | imbalance_engine.py         | Imbalance Engine  | Fusion    |
### orderflow_1m

Status:
DDL_FOUND

DDL Source:
features/orderflow_engine.py

Producer:
Orderflow Engine

Consumers:

* orderflow_signals
* Fusion Engines
* Execution Layer

Primary Key:
(instrument_key, ts)

Columns:

* instrument_key
* ts
* open
* high
* low
* close
* volume
* buy_volume
* sell_volume
* delta
* cumulative_delta
* volume_avg
* volume_ratio
* imbalance_ratio
* price_change_pct
* candle_range_pct
* body_pct
* absorption_score
* exhaustion_score
* imbalance_score
* breakout_score
* orderflow_score
* orderflow_label
* created_at

Reads:
trading_os_pro.ohlc_1m

Writes:
trading_os_pro.orderflow_1m

---

### orderflow_signals

Status:
DDL_FOUND

DDL Source:
features/orderflow_engine.py

Producer:
Orderflow Engine

Consumers:

* Fusion Engine
* Execution Layer

Primary Key:
id (BIGSERIAL)

Unique Constraint:
(instrument_key, ts, signal_type)

Columns:

* id
* instrument_key
* ts
* signal_type
* orderflow_score
* delta
* imbalance_ratio
* volume_ratio
* close
* reason
* created_at

Reads:
trading_os_pro.orderflow_1m

Writes:
trading_os_pro.orderflow_signals

---
# Advanced Orderflow Analytics Layer

| Table                             | Exists | DDL       | Producer                    |
| --------------------------------- | ------ | --------- | --------------------------- |
| absorption_signals_depth30        | NO     | DDL_FOUND | absorption_detector.py      |
| spoof_signals_depth30             | NO     | DDL_FOUND | spoof_detector.py           |
| stacked_liquidity_signals_depth30 | NO     | DDL_FOUND | stacked_liquidity_engine.py |
| orderflow_fusion_signals          | NO     | DDL_FOUND | orderflow_fusion_engine.py  |

---
### orderflow_signals_depth30

Status:
DDL_FOUND

Source:
analytics/imbalance_engine.py

Exists:
NO

Producer:

* imbalance_engine.py

Consumers:

* orderflow_fusion_engine.py

Purpose:

Measures bid/ask pressure across the order book and produces directional imbalance signals.

Primary Key:

(instrument_key)

DDL:

```sql
CREATE TABLE trading_os_pro.orderflow_signals_depth30 (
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
```

Signal Logic:

Imbalance Formula:

```text
(bid_qty - ask_qty) / (bid_qty + ask_qty)
```

Pressure Score:

```text
imbalance_5  * 50
+ imbalance_10 * 30
+ imbalance_30 * 20
```

Possible Signals:

* STRONG_BUY_PRESSURE
* BUY_PRESSURE
* NEUTRAL
* SELL_PRESSURE
* STRONG_SELL_PRESSURE

Dependencies:

* trading_os_pro.orderbook_depth_30

Feeds:

* trading_os_pro.orderflow_fusion_signals

Confidence:
VERY HIGH

```
```

### absorption_signals_depth30

Status:
DDL_FOUND

Source:
analytics/absorption_detector.py

Primary Key:

(instrument_key)

Columns:

* instrument_key TEXT PRIMARY KEY
* ts TIMESTAMP
* ltp REAL
* signal TEXT
* score REAL
* price_change REAL
* bid_refill REAL
* ask_refill REAL
* bid_q1 BIGINT
* bid_q5 BIGINT
* ask_q1 BIGINT
* ask_q5 BIGINT
* reason TEXT
* updated_at TIMESTAMP

Purpose:

Detects bid/ask absorption behavior from depth snapshots.

Signals:

* BUY_ABSORPTION
* SELL_ABSORPTION

---

### spoof_signals_depth30

Status:
DDL_FOUND

Source:
analytics/spoof_detector.py

Primary Key:

(instrument_key)

Columns:

* instrument_key TEXT PRIMARY KEY
* ts TIMESTAMP
* ltp REAL
* signal TEXT
* score REAL
* side TEXT
* level_no INTEGER
* wall_price REAL
* max_qty BIGINT
* current_qty BIGINT
* disappear_ratio REAL
* price_change REAL
* reason TEXT
* updated_at TIMESTAMP

Purpose:

Detects disappearing bid/ask walls.

Signals:

* SPOOF_BID_REMOVED
* SPOOF_ASK_REMOVED

---

### stacked_liquidity_signals_depth30

Status:
DDL_FOUND

Source:
analytics/stacked_liquidity_engine.py

Primary Key:

(instrument_key)

Columns:

* instrument_key TEXT PRIMARY KEY
* ts TIMESTAMP
* ltp REAL
* signal TEXT
* score REAL
* side TEXT
* stacked_levels INTEGER
* total_stack_qty BIGINT
* max_level_qty BIGINT
* nearest_wall_level INTEGER
* nearest_wall_price REAL
* reason TEXT
* updated_at TIMESTAMP

Purpose:

Detects stacked support/resistance liquidity.

Signals:

* STACKED_BID_SUPPORT
* STACKED_ASK_RESISTANCE

---

### orderflow_fusion_signals

Status:
DDL_FOUND

Source:
analytics/orderflow_fusion_engine.py

Primary Key:

(instrument_key)

Columns:

* instrument_key TEXT PRIMARY KEY
* ts TIMESTAMP
* ltp REAL
* imbalance_score REAL
* absorption_score REAL
* spoof_score REAL
* stacked_score REAL
* final_score REAL
* confidence REAL
* bias TEXT
* reason TEXT
* updated_at TIMESTAMP

Purpose:

Combines all orderflow engines into a single directional score.

Inputs:

* orderflow_signals_depth30
* absorption_signals_depth30
* spoof_signals_depth30
* stacked_liquidity_signals_depth30

Outputs:

* STRONG_LONG
* LONG_BIAS
* NEUTRAL
* SHORT_BIAS
* STRONG_SHORT

# Execution Layer

## orders

Status:
REFERENCED

DDL:
Not found yet

Observed Columns:

* instrument_key
* side
* price
* qty
* status
* stop_loss
* target_price
* ts

Observed Inserts:

INSERT INTO trading_os_pro.orders
(instrument_key, side, price, qty,
 status, stop_loss, target_price, ts)

Producers:

* paper_executor.py
* order_router.py
* exit_engine.py

Consumers:

* streamlit_app.py
* performance_report.py

Purpose:

Order audit log.

Action:

Recover DDL.

---

## positions

Status:
REFERENCED

DDL:
Not found yet

Observed Columns:

* instrument_key
* side
* avg_price
* qty
* stop_loss
* target_price
* last_update

Observed Inserts:

INSERT INTO trading_os_pro.positions
(instrument_key, side, avg_price,
 qty, stop_loss, target_price)

Observed Updates:

UPDATE trading_os_pro.positions

Observed Deletes:

DELETE FROM trading_os_pro.positions

Producers:

* paper_executor.py
* order_router.py

Consumers:

* exit_engine.py
* risk_engine.py
* pnl_dashboard.py
* streamlit_app.py

Purpose:

Current open positions state table.

Likely Primary Key:

(instrument_key)

Action:

Recover DDL.

---

## trade_outcomes

Status:
REFERENCED

DDL:
Not found yet

Observed Columns:

* instrument_key
* symbol
* name
* side
* qty
* entry_price
* exit_price
* pnl
* pnl_pct
* exit_reason
* entry_ts
* exit_ts

Observed Inserts:

INSERT INTO trading_os_pro.trade_outcomes

Producers:

* exit_engine.py
* order_router.py
* backtest_engine.py

Consumers:

* pnl_dashboard.py
* auto_learning.py
* train_win_model.py

Purpose:

Permanent trade journal.

Action:

Recover DDL.

---

## trade_cooldown

Status:
REFERENCED

DDL:
Not found yet

Observed Columns:

* instrument_key
* last_trade_ts

Observed Inserts:

INSERT INTO trading_os_pro.trade_cooldown

Producers:

* paper_executor.py

Consumers:

* paper_executor.py

Purpose:

Prevents repeated entries in same symbol.

Likely Primary Key:

(instrument_key)

Action:

Recover DDL.

---

# Execution Layer

| Table          | Exists | DDL         | Producer        | Consumers      |
|---------------|--------|-------------|-----------------|----------------|
| orders         | NO     | MISSING_DDL | paper_executor, order_router, exit_engine | UI, analytics |
| positions      | NO     | MISSING_DDL | paper_executor, order_router | exit_engine, risk_engine, UI |
| trade_outcomes | NO     | MISSING_DDL | exit_engine, order_router, backtest_engine | analytics |
| trade_cooldown | NO     | MISSING_DDL | paper_executor | paper_executor |

## positions

Status:
REFERENCED

DDL:
PARTIALLY RECOVERED

Purpose:
Live portfolio state table containing all currently open positions.

Observed Columns:

* instrument_key
* side
* avg_price
* qty
* stop_loss
* target_price
* last_update

Observed Reads:

SELECT
    instrument_key,
    side,
    qty,
    avg_price,
    stop_loss,
    target_price
FROM trading_os_pro.positions

Observed Writes:

INSERT INTO trading_os_pro.positions
(
    instrument_key,
    side,
    avg_price,
    qty,
    stop_loss,
    target_price
)

Observed Updates:

UPDATE trading_os_pro.positions
SET stop_loss = %s,
    last_update = NOW()

ON CONFLICT:

ON CONFLICT (instrument_key)

Consumers:

* execution/exit_engine.py
* execution/order_router.py
* execution/paper_executor.py
* portfolio/risk_engine.py
* ui/pnl_dashboard.py
* ui/streamlit_app.py
CREATE TABLE trading_os_pro.positions (
    instrument_key TEXT PRIMARY KEY,

    side TEXT NOT NULL,

    avg_price NUMERIC,
    qty INTEGER,

    stop_loss NUMERIC,
    target_price NUMERIC,

    last_update TIMESTAMP DEFAULT NOW()
);

Confidence:
VERY HIGH
## orders

Status:
REFERENCED

DDL:
PARTIAL RECOVERY

Purpose:
Permanent order audit log.

Observed Columns:

* instrument_key
* side
* price
* qty
* status
* stop_loss
* target_price
* ts

Observed Inserts:

INSERT INTO trading_os_pro.orders
(
    instrument_key,
    side,
    price,
    qty,
    status,
    stop_loss,
    target_price,
    ts
)

INSERT INTO trading_os_pro.orders
(
    instrument_key,
    side,
    price,
    qty,
    status,
    ts
)

Consumers:

* performance_report.py
* streamlit_app.py

Likely DDL:

CREATE TABLE trading_os_pro.orders (
    id BIGSERIAL PRIMARY KEY,

    instrument_key TEXT,
    side TEXT,

    price NUMERIC,
    qty INTEGER,

    status TEXT,

    stop_loss NUMERIC,
    target_price NUMERIC,

    ts TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW()
);

Confidence:
HIGH
## trade_cooldown

Status:
REFERENCED

DDL:
RECOVERABLE

Purpose:
Prevents immediate re-entry after trade execution.

Observed Columns:

* instrument_key
* last_trade_ts

Observed SQL:

INSERT INTO trading_os_pro.trade_cooldown
(
    instrument_key,
    last_trade_ts
)

ON CONFLICT (instrument_key)
DO UPDATE

Likely DDL:

CREATE TABLE trading_os_pro.trade_cooldown (
    instrument_key TEXT PRIMARY KEY,
    last_trade_ts TIMESTAMP NOT NULL
);

Confidence:
VERY HIGH


## trade_outcomes

Status:
HIGH_CONFIDENCE_RECOVERY

DDL:
RECOVERED FROM CODE

Purpose:
Permanent trade journal used for:

* P&L dashboard
* ML training
* Auto-learning
* Backtesting analytics
* Performance reports

Observed Columns:

* instrument_key
* symbol
* name
* side
* qty
* entry_price
* exit_price
* pnl
* pnl_pct
* exit_reason
* entry_ts
* exit_ts
* created_at

Observed Inserts:

Execution Path #1
(exit_engine.py)

INSERT INTO trade_outcomes
(
    instrument_key,
    side,
    entry_price,
    exit_price,
    qty,
    pnl,
    pnl_pct,
    exit_reason,
    entry_ts
)

Execution Path #2
(order_router.py)

INSERT INTO trade_outcomes
(
    instrument_key,
    symbol,
    name,
    side,
    qty,
    entry_price,
    exit_price,
    pnl,
    pnl_pct,
    exit_reason,
    entry_ts,
    exit_ts
)

Consumers:

learning/auto_learning.py

Uses:

* symbol
* pnl
* pnl_pct

learning/train_win_model.py

Uses:

* instrument_key
* entry_ts
* side
* pnl

ui/pnl_dashboard.py

Uses:

* pnl
* created_at
* instrument_key

Likely DDL:

CREATE TABLE trading_os_pro.trade_outcomes (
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

Confidence:
VERY HIGH

---
# Learning Layer

| Table           | Exists | DDL                      | Producer         | Consumers      |
| --------------- | ------ | ------------------------ | ---------------- | -------------- |
| strategy_config | NO     | HIGH_CONFIDENCE_RECOVERY | auto_learning.py | Trading Engine |

---

### strategy_config

Status:
HIGH_CONFIDENCE_RECOVERY

DDL:
RECOVERED FROM CODE

Producer:

* learning/auto_learning.py

Purpose:

Stores learned strategy parameters derived from historical trade outcomes.

Observed Columns:

* min_score
* blocked_symbols

Observed Insert:

```sql
INSERT INTO trading_os_pro.strategy_config
(min_score, blocked_symbols)
VALUES (%s, %s)
```

Likely DDL:

```sql
CREATE TABLE trading_os_pro.strategy_config (
    id BIGSERIAL PRIMARY KEY,

    min_score NUMERIC,

    blocked_symbols TEXT[],

    created_at TIMESTAMP DEFAULT NOW()
);
```

Confidence:
HIGH

---

# Alpha Layer

| Table               | Exists | DDL                      | Producer                      | Consumers          |
| ------------------- | ------ | ------------------------ | ----------------------------- | ------------------ |
| alpha_signals_daily | NO     | HIGH_CONFIDENCE_RECOVERY | worldquant_20_alpha_engine.py | Research / Ranking |
### alpha_signals_daily

Status:
HIGH_CONFIDENCE_RECOVERY

DDL:
RECOVERED FROM CODE

Producer:

* features/worldquant_20_alpha_engine.py

Purpose:

Stores daily WorldQuant-style alpha factors and aggregate alpha rankings.

Source Data:

* trading_os_pro.ohlc_1m

Generated Fields:

* alpha_002
* alpha_005
* alpha_007
* alpha_009
* alpha_012
* alpha_021
* alpha_025
* alpha_028
* alpha_031
* alpha_034
* alpha_038
* alpha_041
* alpha_042
* alpha_043
* alpha_046
* alpha_049
* alpha_051
* alpha_052
* alpha_053
* alpha_101
* mega_alpha

Observed Insert Columns:

* ts
* symbol
* alpha_002
* alpha_005
* alpha_007
* alpha_009
* alpha_012
* alpha_021
* alpha_025
* alpha_028
* alpha_031
* alpha_034
* alpha_038
* alpha_041
* alpha_042
* alpha_043
* alpha_046
* alpha_049
* alpha_051
* alpha_052
* alpha_053
* alpha_101
* mega_alpha

Observed Conflict Key:

```sql
ON CONFLICT (ts, symbol)
```

Likely Primary Key:

(ts, symbol)

Likely DDL:

```sql
CREATE TABLE trading_os_pro.alpha_signals_daily (
    ts DATE NOT NULL,
    symbol TEXT NOT NULL,

    alpha_002 NUMERIC,
    alpha_005 NUMERIC,
    alpha_007 NUMERIC,
    alpha_009 NUMERIC,
    alpha_012 NUMERIC,

    alpha_021 NUMERIC,
    alpha_025 NUMERIC,
    alpha_028 NUMERIC,
    alpha_031 NUMERIC,
    alpha_034 NUMERIC,

    alpha_038 NUMERIC,
    alpha_041 NUMERIC,
    alpha_042 NUMERIC,
    alpha_043 NUMERIC,
    alpha_046 NUMERIC,

    alpha_049 NUMERIC,
    alpha_051 NUMERIC,
    alpha_052 NUMERIC,
    alpha_053 NUMERIC,
    alpha_101 NUMERIC,

    mega_alpha NUMERIC,

    created_at TIMESTAMP DEFAULT NOW(),

    PRIMARY KEY (ts, symbol)
);
```

Confidence:
VERY HIGH

---

# Risk Layer

| Table           | Exists | DDL     | Producer       | Consumers   |
| --------------- | ------ | ------- | -------------- | ----------- |
| risk_state      | NO     | UNKNOWN | Risk Engine    | Execution   |
| trailing_state  | NO     | UNKNOWN | Risk Engine    | Exit Engine |
| trade_cooldown  | NO     | UNKNOWN | Risk Engine    | Execution   |
| strategy_config | NO     | UNKNOWN | Config Manager | Strategies  |

---

# Activation Sequence

1. instrument_master
2. ohlc_1m
3. dhan_quote_state
4. upstox_ltpc_state
5. orderbook_depth_30
6. feature_intraday
7. signals
8. signal_scores
9. trade_signals
10. orderflow_1m
11. orderflow_signals
12. fusion tables
13. orders
14. positions
15. risk tables

---

# Current Recovery Status

Infrastructure      : COMPLETE
Database            : COMPLETE
Storage             : COMPLETE
Research Warehouse  : COMPLETE

TradingOS_Pro Schema:
Initialized Tables  : 2
Expected Tables     : ~25+

Next Objective:
Extract all remaining DDL definitions before creating any PostgreSQL objects.
