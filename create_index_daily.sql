CREATE TABLE IF NOT EXISTS public.index_daily (

    index_name TEXT NOT NULL,

    trade_date DATE NOT NULL,

    open DOUBLE PRECISION,
    high DOUBLE PRECISION,
    low DOUBLE PRECISION,
    close DOUBLE PRECISION,

    volume DOUBLE PRECISION,

    turnover DOUBLE PRECISION,

    source TEXT DEFAULT 'index_history',

    loaded_at TIMESTAMPTZ DEFAULT NOW(),

    PRIMARY KEY (
        index_name,
        trade_date
    )
);

CREATE INDEX IF NOT EXISTS idx_index_daily_name
ON public.index_daily(index_name);

CREATE INDEX IF NOT EXISTS idx_index_daily_date
ON public.index_daily(trade_date);
