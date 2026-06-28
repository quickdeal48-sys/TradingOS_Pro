CREATE TABLE IF NOT EXISTS public.nse_fo_eod (

    instrument TEXT,
    symbol TEXT,

    expiry_dt DATE,
    strike_pr DOUBLE PRECISION,
    option_typ TEXT,

    trade_date DATE,

    open DOUBLE PRECISION,
    high DOUBLE PRECISION,
    low DOUBLE PRECISION,
    close DOUBLE PRECISION,
    settle_pr DOUBLE PRECISION,

    contracts BIGINT,
    val_inlakh DOUBLE PRECISION,

    open_int BIGINT,
    chg_in_oi BIGINT,

    exchange TEXT DEFAULT 'NSEFO',

    loaded_at TIMESTAMPTZ DEFAULT NOW(),

    PRIMARY KEY (
        instrument,
        symbol,
        expiry_dt,
        strike_pr,
        option_typ,
        trade_date
    )
);

CREATE INDEX IF NOT EXISTS idx_nse_fo_symbol
ON public.nse_fo_eod(symbol);

CREATE INDEX IF NOT EXISTS idx_nse_fo_expiry
ON public.nse_fo_eod(expiry_dt);

CREATE INDEX IF NOT EXISTS idx_nse_fo_trade_date
ON public.nse_fo_eod(trade_date);

CREATE INDEX IF NOT EXISTS idx_nse_fo_open_int
ON public.nse_fo_eod(open_int);
