@echo off
title TradingOS Emergency STOP

echo ======================================
echo  TradingOS Emergency STOP
echo ======================================

echo Stopping TradingOS core and workers...

wsl bash -lc "pkill -f 'core.orchestrator' || true"
wsl bash -lc "pkill -f 'upstox_ws_engine' || true"
wsl bash -lc "pkill -f 'upstox_orderflow_ws_engine' || true"
wsl bash -lc "pkill -f 'feature_intraday' || true"
wsl bash -lc "pkill -f 'orderflow_engine' || true"
wsl bash -lc "pkill -f 'ohlc_signal_engine' || true"
wsl bash -lc "pkill -f 'signal_engine' || true"
wsl bash -lc "pkill -f 'rank_signals' || true"
wsl bash -lc "pkill -f 'ml_rank_signals' || true"
wsl bash -lc "pkill -f 'risk_engine' || true"
wsl bash -lc "pkill -f 'paper_executor' || true"
wsl bash -lc "pkill -f 'exit_engine' || true"
wsl bash -lc "pkill -f 'alert_router' || true"
wsl bash -lc "pkill -f streamlit || true"

echo.
echo TradingOS emergency stop completed.
timeout /t 2 >nul
exit
