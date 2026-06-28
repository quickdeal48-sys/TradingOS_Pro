# Orchestrator Map

Generated: 2026-05-23 19:14:35 IST

## Daemon Workers

- `upstox_ws` → `ingestion.upstox_ws_engine`
- `upstox_orderflow_ws` → `ingestion.upstox_orderflow_ws_engine`
- `feature_intraday` → `features.feature_intraday`
- `orderflow_engine` → `features.orderflow_engine`
- `ohlc_signal_engine` → `signals.ohlc_signal_engine`

## Scheduled Jobs

- `signal_engine` → `strategies.signal_engine`
- `rank_signals` → `intelligence.rank_signals`
- `ml_rank_signals` → `intelligence.ml_rank_signals`
- `risk_engine` → `portfolio.risk_engine`
- `paper_executor` → `execution.paper_executor`
- `exit_engine` → `execution.exit_engine`
- `alert_router` → `ui.alert_router`