CREATE TABLE IF NOT EXISTS public.mcx_eod (

    instrument_name TEXT,
    symbol TEXT,

    expiry_date DATE,

    option_type TEXT,
    strike_price DOUBLE PRECISION,

    trade_date DATE,

    open DOUBLE PRECISION,
    high DOUBLE PRECISION,
    low DOUBLE PRECISION,
    close DOUBLE PRECISION,

    previous_close DOUBLE PRECISION,

    volume_in_lots BIGINT,
    volume_text TEXT,

    value_in_lakhs DOUBLE PRECISION,

    open_interest_in_lots BIGINT,

    exchange TEXT DEFAULT 'MCX',

    loaded_at TIMESTAMPTZ DEFAULT NOW(),

    PRIMARY KEY (
        instrument_name,
        symbol,
        expiry_date,
        option_type,
        strike_price,
        trade_date
    )
);

CREATE INDEX IF NOT EXISTS idx_mcx_symbol
ON public.mcx_eod(symbol);

CREATE INDEX IF NOT EXISTS idx_mcx_expiry
ON public.mcx_eod(expiry_date);

CREATE INDEX IF NOT EXISTS idx_mcx_trade_date
ON public.mcx_eod(trade_date);

CREATE INDEX IF NOT EXISTS idx_mcx_oi
ON public.mcx_eod(open_interest_in_lots);
