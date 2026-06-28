@echo off
title TradingOS START

echo ======================================
echo TradingOS Professional Startup
echo ======================================

REM Check if orchestrator already running
wsl bash -lc "pgrep -f 'core.orchestrator' > /dev/null"

if %ERRORLEVEL%==0 (
    echo TradingOS core already running.
    goto dashboards
)

echo Starting TradingOS Core...

start "TradingOS Core" powershell -NoExit -Command "wsl bash -lc 'cd /mnt/e/Trading/TradingOS_Pro && source venv/bin/activate && export PYTHONPATH=/mnt/e/Trading/TradingOS_Pro && python -m core.orchestrator'"

timeout /t 5 >nul

:dashboards

echo Starting dashboards...

start "" "E:\Trading\TradingOS_Pro\TradingOS_UI_Launcher.bat"

echo Startup complete.
