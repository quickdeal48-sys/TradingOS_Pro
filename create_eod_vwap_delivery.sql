CREATE TABLE IF NOT EXISTS public.eod_vwap_delivery (

    symbol TEXT NOT NULL,

    trade_date DATE NOT NULL,

    series TEXT,

    prev_close DOUBLE PRECISION,

    open DOUBLE PRECISION,
    high DOUBLE PRECISION,
    low DOUBLE PRECISION,

    last DOUBLE PRECISION,
    close DOUBLE PRECISION,

    vwap DOUBLE PRECISION,

    volume BIGINT,

    turnover DOUBLE PRECISION,

    trades BIGINT,

    deliverable_volume BIGINT,

    pct_deliverable DOUBLE PRECISION,

    source TEXT DEFAULT 'eod_vwap',

    loaded_at TIMESTAMPTZ DEFAULT NOW(),

    PRIMARY KEY (
        symbol,
        trade_date
    )
);

CREATE INDEX IF NOT EXISTS idx_eod_vwap_symbol
ON public.eod_vwap_delivery(symbol);

CREATE INDEX IF NOT EXISTS idx_eod_vwap_trade_date
ON public.eod_vwap_delivery(trade_date);

CREATE INDEX IF NOT EXISTS idx_eod_vwap_deliverable
ON public.eod_vwap_delivery(deliverable_volume);
