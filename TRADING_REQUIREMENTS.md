# TradingOS_Pro — Trading Requirements Architecture

## Core Decision

The system should automatically manage trading requirements using a dynamic, layered architecture.

No fixed 2657-symbol WebSocket subscription for live trading.

The system will use:

- Static master universe only for discovery
- Dynamic 200–300 symbols for live FULL feed
- Dynamic 10–20 symbols for Depth-30 orderflow
- Risk-controlled execution only after confirmation

---

## Layer 0 — Static Discovery Universe

Source:

```text
/mnt/e/Trading/Config/nse_cash_equity_only.csv
