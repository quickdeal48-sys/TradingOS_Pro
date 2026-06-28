CREATE SCHEMA IF NOT EXISTS trading_os_pro;

DROP TABLE IF EXISTS trading_os_pro.ml_features;

CREATE TABLE trading_os_pro.ml_features (
    id BIGSERIAL PRIMARY KEY,

    symbol TEXT NOT NULL,
    signal_ts TIMESTAMPTZ NOT NULL,

    balance_bars INTEGER,
    expansion_ratio DOUBLE PRECISION,
    volume_burst DOUBLE PRECISION,
    close_position DOUBLE PRECISION,
    r_value DOUBLE PRECISION,

    balance_bucket INTEGER,
    expansion_bucket INTEGER,
    hour_ist INTEGER,

    label_2r INTEGER,
    r_multiple DOUBLE PRECISION,

    source TEXT DEFAULT 'ep_ml_features_csv',
    loaded_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_ml_features_symbol_ts
ON trading_os_pro.ml_features (symbol, signal_ts);

CREATE INDEX IF NOT EXISTS idx_ml_features_label
ON trading_os_pro.ml_features (label_2r);

CREATE INDEX IF NOT EXISTS idx_ml_features_r_multiple
ON trading_os_pro.ml_features (r_multiple);
