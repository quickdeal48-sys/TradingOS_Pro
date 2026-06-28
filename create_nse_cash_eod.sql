CREATE TABLE IF NOT EXISTS public.nse_cash_eod (

    symbol TEXT NOT NULL,
    series TEXT,
    isin TEXT,

    trade_date DATE NOT NULL,

    open DOUBLE PRECISION,
    high DOUBLE PRECISION,
    low DOUBLE PRECISION,
    close DOUBLE PRECISION,

    last DOUBLE PRECISION,
    prevclose DOUBLE PRECISION,

    volume BIGINT,
    turnover DOUBLE PRECISION,
    total_trades BIGINT,

    exchange TEXT DEFAULT 'NSE',

    loaded_at TIMESTAMPTZ DEFAULT NOW(),

    PRIMARY KEY (symbol, trade_date, series)
);

CREATE INDEX IF NOT EXISTS idx_nse_cash_eod_date
ON public.nse_cash_eod (trade_date);

CREATE INDEX IF NOT EXISTS idx_nse_cash_eod_symbol
ON public.nse_cash_eod (symbol);

CREATE INDEX IF NOT EXISTS idx_nse_cash_eod_isin
ON public.nse_cash_eod (isin);
