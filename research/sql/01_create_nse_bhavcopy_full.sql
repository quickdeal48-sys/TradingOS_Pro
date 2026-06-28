\timing on

CREATE TABLE IF NOT EXISTS research.nse_bhavcopy_full
(
    trade_date        date NOT NULL,
    symbol            text NOT NULL,
    series            text,
    isin              text,

    open_price        numeric,
    high_price        numeric,
    low_price         numeric,
    close_price       numeric,
    avg_price         numeric,

    volume            bigint,
    turnover          numeric,
    total_trades      bigint,

    delivery_qty      bigint,
    delivery_percent  numeric,

    vwap              numeric,

    market_type       text NOT NULL,     -- EQ / SME
    source_file       text NOT NULL,
    imported_at       timestamp DEFAULT now(),

    PRIMARY KEY (trade_date, symbol, market_type)
);

CREATE INDEX IF NOT EXISTS idx_bhavcopy_full_symbol
ON research.nse_bhavcopy_full(symbol);

CREATE INDEX IF NOT EXISTS idx_bhavcopy_full_date
ON research.nse_bhavcopy_full(trade_date);

CREATE INDEX IF NOT EXISTS idx_bhavcopy_full_market_type
ON research.nse_bhavcopy_full(market_type);

CREATE TABLE IF NOT EXISTS research.import_history
(
    import_id        serial PRIMARY KEY,
    dataset_name     text NOT NULL,
    source_file      text NOT NULL UNIQUE,
    file_size_bytes  bigint,
    file_checksum    text,
    rows_loaded      integer,
    first_date       date,
    last_date        date,
    status           text,
    error_message    text,
    imported_at      timestamp DEFAULT now()
);

\echo ''
\echo '============================================'
\echo ' nse_bhavcopy_full + import_history created'
\echo '============================================'
