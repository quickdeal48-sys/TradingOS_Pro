#!/bin/bash

echo "======================================"
echo " TradingOS Core Launcher"
echo "======================================"

cd /mnt/e/Trading/TradingOS_Pro || exit 1

echo "Activating venv..."
source venv/bin/activate

echo "Starting TradingOS orchestrator..."
export PYTHONPATH=.

python -m core.orchestrator
