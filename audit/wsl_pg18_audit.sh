#!/usr/bin/env bash

# ============================================================
# WSL PostgreSQL 18 + Timescale FULL AUDIT
# READ-ONLY
# ============================================================

set -e

# ============================================================
# DATABASE CONFIG
# ============================================================

DB_HOST="127.0.0.1"
DB_PORT="5433"
DB_NAME="trading"
DB_USER="postgres"

# IMPORTANT:
# REPLACE WITH YOUR REAL PASSWORD
DB_PASS="StrongPass123"

# ============================================================
# OUTPUT FILE
# ============================================================

mkdir -p /mnt/e/Trading/TradingOS_Pro/reports

OUT="/mnt/e/Trading/TradingOS_Pro/reports/wsl_pg18_audit_$(date +%Y%m%d_%H%M%S).txt"

echo "Writing audit to: $OUT"

# ============================================================
# HELPER FUNCTION
# ============================================================

run_query () {
    local SQL="$1"

    PGPASSWORD="$DB_PASS" psql \
        -U "$DB_USER" \
        -h "$DB_HOST" \
        -p "$DB_PORT" \
        -d "$DB_NAME" \
        -c "$SQL"
}

# ============================================================
# START AUDIT
# ============================================================

{

echo "=================================================="
echo "WSL POSTGRES 18 + TIMESCALE AUDIT"
echo "=================================================="

date
echo

# ============================================================
# CLUSTERS
# ============================================================

echo "---------------- CLUSTERS ----------------"

pg_lsclusters

echo

# ============================================================
# VERSION
# ============================================================

echo "---------------- DATABASE VERSION ----------------"

run_query "
SELECT version();
"

echo

# ============================================================
# EXTENSIONS
# ============================================================

echo "---------------- EXTENSIONS ----------------"

run_query "
SELECT extname
FROM pg_extension
ORDER BY extname;
"

echo

# ============================================================
# DATABASE SIZE
# ============================================================

echo "---------------- DATABASE SIZE ----------------"

run_query "
SELECT
    pg_size_pretty(pg_database_size('$DB_NAME')) AS trading_db_size;
"

echo

# ============================================================
# HYPERTABLES
# ============================================================

echo "---------------- HYPERTABLES ----------------"

run_query "
SELECT
    hypertable_schema,
    hypertable_name,
    owner,
    num_dimensions,
    num_chunks,
    compression_enabled,
    primary_dimension,
    primary_dimension_type
FROM timescaledb_information.hypertables
ORDER BY hypertable_schema, hypertable_name;
"

echo

# ============================================================
# BIGGEST TABLES
# ============================================================

echo "---------------- BIGGEST TABLES ----------------"

run_query "
SELECT
    schemaname,
    relname AS table_name,
    pg_size_pretty(pg_total_relation_size(relid)) AS total_size
FROM pg_catalog.pg_statio_user_tables
ORDER BY pg_total_relation_size(relid) DESC
LIMIT 30;
"

echo

# ============================================================
# OHLC STATUS
# ============================================================

echo "---------------- OHLC INTRADAY STATUS ----------------"

run_query "
SELECT
    COUNT(*) AS total_rows,
    MIN(ts) AS oldest_ts,
    MAX(ts) AS latest_ts
FROM public.ohlc_intraday;
"

echo

# ============================================================
# DAILY COVERAGE
# ============================================================

echo "---------------- DAILY COVERAGE (LAST 40 DAYS) ----------------"

run_query "
SELECT
    DATE(ts) AS trade_date,
    COUNT(*) AS rows
FROM public.ohlc_intraday
GROUP BY DATE(ts)
ORDER BY trade_date DESC
LIMIT 40;
"

echo

# ============================================================
# FEATURE STATUS
# ============================================================

echo "---------------- FEATURE / SIGNAL STATUS ----------------"

run_query "
SELECT
    'feature_intraday' AS table_name,
    MAX(ts)
FROM trading_os_pro.feature_intraday

UNION ALL

SELECT
    'signals',
    MAX(ts)
FROM trading_os_pro.signals;
"

echo

# ============================================================
# INDEXES
# ============================================================

echo "---------------- OHLC INDEXES ----------------"

run_query "
SELECT
    indexname,
    indexdef
FROM pg_indexes
WHERE schemaname='public'
AND tablename='ohlc_intraday'
ORDER BY indexname;
"

echo

# ============================================================
# CHUNKS
# ============================================================

echo "---------------- TIMESCALE CHUNKS ----------------"

run_query "
SELECT
    hypertable_name,
    chunk_name,
    range_start,
    range_end
FROM timescaledb_information.chunks
WHERE hypertable_name='ohlc_intraday'
ORDER BY range_start DESC
LIMIT 20;
"

echo

# ============================================================
# TOP SYMBOLS
# ============================================================

echo "---------------- TOP SYMBOL COUNTS ----------------"

run_query "
SELECT
    symbol,
    COUNT(*) AS rows
FROM public.ohlc_intraday
GROUP BY symbol
ORDER BY rows DESC
LIMIT 20;
"

echo

# ============================================================
# INTERVALS
# ============================================================

echo "---------------- INTERVALS ----------------"

run_query "
SELECT DISTINCT interval
FROM public.ohlc_intraday
ORDER BY interval;
"

echo

# ============================================================
# DONE
# ============================================================

echo "=================================================="
echo "AUDIT COMPLETE"
echo "=================================================="

} | tee "$OUT"

echo
echo "DONE: $OUT"
