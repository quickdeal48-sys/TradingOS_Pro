@echo off
title TradingOS UI Launcher

REM --- Kill existing dashboards first to avoid duplicates ---
wsl bash -lc "pkill -f 'ui/streamlit_app.py' || true"
wsl bash -lc "pkill -f 'live_orderflow_dashboard.py' || true"
wsl bash -lc "pkill -f 'pnl_dashboard.py' || true"

timeout /t 2 >nul

wt ^
new-tab --title "Main Dashboard" wsl bash -lc "cd /mnt/e/Trading/TradingOS_Pro && source venv/bin/activate && export PYTHONPATH=/mnt/e/Trading/TradingOS_Pro && streamlit run ui/streamlit_app.py" ^
; new-tab --title "Orderflow Dashboard" wsl bash -lc "cd /mnt/e/Trading/TradingOS_Pro && source venv/bin/activate && export PYTHONPATH=/mnt/e/Trading/TradingOS_Pro && streamlit run dashboard/live_orderflow_dashboard.py" ^
; new-tab --title "P&L Dashboard" wsl bash -lc "cd /mnt/e/Trading/TradingOS_Pro && source venv/bin/activate && export PYTHONPATH=/mnt/e/Trading/TradingOS_Pro && streamlit run ui/pnl_dashboard.py"

timeout /t 8 >nul

start http://localhost:8501
start http://localhost:8504
start http://localhost:8505
