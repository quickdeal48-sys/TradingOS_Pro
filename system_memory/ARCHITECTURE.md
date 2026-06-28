# TradingOS_Pro Architecture Memory

Generated: 2026-05-23 19:14:35 IST

## Current Architecture Principle

TradingOS_Pro uses a controlled modular architecture:

- Windows controls scheduled/manual launch points.
- WSL executes Python trading services.
- PostgreSQL/TimescaleDB is the central data plane.
- `core/orchestrator.py` controls intraday daemons and jobs.
- Post-market/night jobs may be controlled by Windows Task Scheduler.

## Live Trading Layer

Expected live components:

- `upstox_ws` → `ingestion.upstox_ws_engine`
- `upstox_orderflow_ws` → `ingestion.upstox_orderflow_ws_engine`
- `feature_intraday` → `features.feature_intraday`
- `orderflow_engine` → `features.orderflow_engine`
- `ohlc_signal_engine` → `signals.ohlc_signal_engine`

## Scheduled Intraday Jobs

- `signal_engine` → `strategies.signal_engine`
- `rank_signals` → `intelligence.rank_signals`
- `ml_rank_signals` → `intelligence.ml_rank_signals`
- `risk_engine` → `portfolio.risk_engine`
- `paper_executor` → `execution.paper_executor`
- `exit_engine` → `execution.exit_engine`
- `alert_router` → `ui.alert_router`

## Recommended Ownership

| Area | Owner | Notes |
|---|---|---|
| Intraday live trading | `core/orchestrator.py` | WebSockets, ranking, signals, execution |
| Post-market EOD / NSE FO | Windows Task Scheduler / future `batch/night_orchestrator.py` | Keep separate from live engine |
| Data persistence | PostgreSQL / TimescaleDB | Shared truth |
| Alerts | Telegram via `infra.telegram_alerts` | Centralized monitoring |
| Dashboard | Streamlit/dashboard modules | Visual command center |
