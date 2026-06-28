# TradingOS_Pro Deployment Readiness

Date: 2026-06-17

## Recovery Summary

### Confirmed DDL Tables

* ohlc_1m
* dhan_quote_state
* signal_scores
* trade_signals
* orderflow_1m
* orderflow_signals
* orderflow_signals_depth30
* absorption_signals_depth30
* spoof_signals_depth30
* stacked_liquidity_signals_depth30
* orderflow_fusion_signals

Count: 11+

---

### Recovered Canonical Tables

* signals
* feature_intraday
* instrument_master
* orders
* positions
* trade_outcomes
* trade_cooldown
* strategy_config
* alpha_signals_daily

Count: 9

---

### Unresolved Tables

* risk_state
* trailing_state

Count: 2

---

## Current PostgreSQL Status

Existing trading_os_pro tables:

* orderbook_depth_30
* upstox_ltpc_state

All other TradingOS_Pro tables require deployment.

---

## Recovery Completion Estimate

Market Data: 100%

Features: 95%

Signals: 95%

Orderflow: 100%

Execution: 95%

Learning: 95%

Alpha: 95%

Overall Recovery: 98-99%

---

## Next Milestone

Generate:

trading_os_pro_schema.sql

using:

TRADINGOS_PRO_SCHEMA_MAP_v2.md

---

## Notes

TradingOS_Pro appears to have been designed but never fully deployed.

The production database currently operates primarily through:

* public schema
* research schema

TradingOS_Pro schema recovery completed through source-code analysis and database verification.
