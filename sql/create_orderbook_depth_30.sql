CREATE SCHEMA IF NOT EXISTS trading_os_pro;

CREATE TABLE IF NOT EXISTS trading_os_pro.orderbook_depth_30 (
    instrument_key TEXT PRIMARY KEY,
    ts TIMESTAMP NOT NULL,

    ltp REAL,
    ltq BIGINT,
    cp REAL,
    atp REAL,
    vtt BIGINT,
    tbq BIGINT,
    tsq BIGINT,

    bid_p1 REAL,  bid_q1 BIGINT,  ask_p1 REAL,  ask_q1 BIGINT,
    bid_p2 REAL,  bid_q2 BIGINT,  ask_p2 REAL,  ask_q2 BIGINT,
    bid_p3 REAL,  bid_q3 BIGINT,  ask_p3 REAL,  ask_q3 BIGINT,
    bid_p4 REAL,  bid_q4 BIGINT,  ask_p4 REAL,  ask_q4 BIGINT,
    bid_p5 REAL,  bid_q5 BIGINT,  ask_p5 REAL,  ask_q5 BIGINT,
    bid_p6 REAL,  bid_q6 BIGINT,  ask_p6 REAL,  ask_q6 BIGINT,
    bid_p7 REAL,  bid_q7 BIGINT,  ask_p7 REAL,  ask_q7 BIGINT,
    bid_p8 REAL,  bid_q8 BIGINT,  ask_p8 REAL,  ask_q8 BIGINT,
    bid_p9 REAL,  bid_q9 BIGINT,  ask_p9 REAL,  ask_q9 BIGINT,
    bid_p10 REAL, bid_q10 BIGINT, ask_p10 REAL, ask_q10 BIGINT,

    bid_p11 REAL, bid_q11 BIGINT, ask_p11 REAL, ask_q11 BIGINT,
    bid_p12 REAL, bid_q12 BIGINT, ask_p12 REAL, ask_q12 BIGINT,
    bid_p13 REAL, bid_q13 BIGINT, ask_p13 REAL, ask_q13 BIGINT,
    bid_p14 REAL, bid_q14 BIGINT, ask_p14 REAL, ask_q14 BIGINT,
    bid_p15 REAL, bid_q15 BIGINT, ask_p15 REAL, ask_q15 BIGINT,
    bid_p16 REAL, bid_q16 BIGINT, ask_p16 REAL, ask_q16 BIGINT,
    bid_p17 REAL, bid_q17 BIGINT, ask_p17 REAL, ask_q17 BIGINT,
    bid_p18 REAL, bid_q18 BIGINT, ask_p18 REAL, ask_q18 BIGINT,
    bid_p19 REAL, bid_q19 BIGINT, ask_p19 REAL, ask_q19 BIGINT,
    bid_p20 REAL, bid_q20 BIGINT, ask_p20 REAL, ask_q20 BIGINT,

    bid_p21 REAL, bid_q21 BIGINT, ask_p21 REAL, ask_q21 BIGINT,
    bid_p22 REAL, bid_q22 BIGINT, ask_p22 REAL, ask_q22 BIGINT,
    bid_p23 REAL, bid_q23 BIGINT, ask_p23 REAL, ask_q23 BIGINT,
    bid_p24 REAL, bid_q24 BIGINT, ask_p24 REAL, ask_q24 BIGINT,
    bid_p25 REAL, bid_q25 BIGINT, ask_p25 REAL, ask_q25 BIGINT,
    bid_p26 REAL, bid_q26 BIGINT, ask_p26 REAL, ask_q26 BIGINT,
    bid_p27 REAL, bid_q27 BIGINT, ask_p27 REAL, ask_q27 BIGINT,
    bid_p28 REAL, bid_q28 BIGINT, ask_p28 REAL, ask_q28 BIGINT,
    bid_p29 REAL, bid_q29 BIGINT, ask_p29 REAL, ask_q29 BIGINT,
    bid_p30 REAL, bid_q30 BIGINT, ask_p30 REAL, ask_q30 BIGINT,

    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_orderbook_depth_30_ts
ON trading_os_pro.orderbook_depth_30 (ts DESC);

ALTER TABLE trading_os_pro.orderbook_depth_30
SET (toast_tuple_target = 8160);
