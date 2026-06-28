#!/bin/bash

echo "=================================="
echo "INDEX PIPELINE START"
date
echo "=================================="

source /mnt/e/Trading/TradingOS_Pro/venv/bin/activate

cd /mnt/e/Trading/TradingOS_Pro/pipelines/index_pipeline

python import_atul_index_csvs.py

echo "=================================="
echo "INDEX PIPELINE COMPLETE"
date
echo "=================================="
