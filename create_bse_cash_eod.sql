CREATE TABLE IF NOT EXISTS public.bse_cash_eod (

    sc_code BIGINT,
    sc_name TEXT,

    sc_group TEXT,
    sc_type TEXT,

    trade_date DATE,

    open DOUBLE PRECISION,
    high DOUBLE PRECISION,
    low DOUBLE PRECISION,
    close DOUBLE PRECISION,

    last DOUBLE PRECISION,
    prevclose DOUBLE PRECISION,

    no_trades BIGINT,
    no_of_shrs BIGINT,

    net_turnov DOUBLE PRECISION,

    tdcloindi TEXT,

    exchange TEXT DEFAULT 'BSE',

    loaded_at TIMESTAMPTZ DEFAULT NOW(),

    PRIMARY KEY (
        sc_code,
        trade_date
    )
);

CREATE INDEX IF NOT EXISTS idx_bse_code
ON public.bse_cash_eod(sc_code);

CREATE INDEX IF NOT EXISTS idx_bse_trade_date
ON public.bse_cash_eod(trade_date);

CREATE INDEX IF NOT EXISTS idx_bse_name
ON public.bse_cash_eod(sc_name);
