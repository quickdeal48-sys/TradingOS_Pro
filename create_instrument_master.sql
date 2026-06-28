CREATE TABLE IF NOT EXISTS public.instrument_master (
    id BIGSERIAL PRIMARY KEY,

    exchange TEXT,
    segment TEXT,

    symbol TEXT,
    isin TEXT,

    instrument TEXT,
    expiry_dt DATE,
    strike_pr DOUBLE PRECISION,
    option_typ TEXT,

    instrument_key TEXT,
    security_id TEXT,

    first_seen DATE,
    last_seen DATE,

    active BOOLEAN DEFAULT TRUE,
    source TEXT,
    loaded_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_instrument_master_symbol
ON public.instrument_master(symbol);

CREATE INDEX IF NOT EXISTS idx_instrument_master_isin
ON public.instrument_master(isin);

CREATE INDEX IF NOT EXISTS idx_instrument_master_exchange_segment
ON public.instrument_master(exchange, segment);

CREATE INDEX IF NOT EXISTS idx_instrument_master_contract
ON public.instrument_master(symbol, expiry_dt, strike_pr, option_typ);
