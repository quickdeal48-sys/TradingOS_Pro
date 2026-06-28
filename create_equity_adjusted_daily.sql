CREATE TABLE IF NOT EXISTS public.equity_adjusted_daily (

    symbol TEXT NOT NULL,

    trade_date DATE NOT NULL,

    open DOUBLE PRECISION,
    high DOUBLE PRECISION,
    low DOUBLE PRECISION,
    close DOUBLE PRECISION,

    adj_close DOUBLE PRECISION,

    volume BIGINT,

    source TEXT DEFAULT 'adjusted_history',

    loaded_at TIMESTAMPTZ DEFAULT NOW(),

    PRIMARY KEY (
        symbol,
        trade_date
    )
);

CREATE INDEX IF NOT EXISTS idx_eq_adj_symbol
ON public.equity_adjusted_daily(symbol);

CREATE INDEX IF NOT EXISTS idx_eq_adj_trade_date
ON public.equity_adjusted_daily(trade_date);
