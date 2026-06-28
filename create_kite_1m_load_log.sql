CREATE SCHEMA IF NOT EXISTS data_ops;

CREATE TABLE IF NOT EXISTS data_ops.kite_1m_load_log (
    id BIGSERIAL PRIMARY KEY,
    source_file TEXT UNIQUE,
    symbol TEXT,
    attempted_rows BIGINT,
    inserted_rows BIGINT,
    status TEXT,
    error_text TEXT,
    loaded_at TIMESTAMPTZ DEFAULT NOW()
);
