--
-- PostgreSQL database dump
--

\restrict 6TWc9nYLJfTgqDGVfXPFh03Jo6Hc9p6ggmpzbc1rglhhuE4JQtAgoWfmnz6hOyw

-- Dumped from database version 18.3 (Ubuntu 18.3-1.pgdg24.04+1)
-- Dumped by pg_dump version 18.3 (Ubuntu 18.3-1.pgdg24.04+1)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: trading_os_pro; Type: SCHEMA; Schema: -; Owner: postgres
--

CREATE SCHEMA trading_os_pro;


ALTER SCHEMA trading_os_pro OWNER TO postgres;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: absorption_signals_depth30; Type: TABLE; Schema: trading_os_pro; Owner: postgres
--

CREATE TABLE trading_os_pro.absorption_signals_depth30 (
    instrument_key text NOT NULL,
    ts timestamp without time zone,
    signal text,
    score real,
    updated_at timestamp without time zone DEFAULT now()
);


ALTER TABLE trading_os_pro.absorption_signals_depth30 OWNER TO postgres;

--
-- Name: alpha_signals_daily; Type: TABLE; Schema: trading_os_pro; Owner: postgres
--

CREATE TABLE trading_os_pro.alpha_signals_daily (
    ts date NOT NULL,
    symbol text NOT NULL,
    alpha_002 double precision,
    alpha_005 double precision,
    alpha_007 double precision,
    alpha_009 double precision,
    alpha_012 double precision,
    alpha_021 double precision,
    alpha_025 double precision,
    alpha_028 double precision,
    alpha_031 double precision,
    alpha_034 double precision,
    alpha_038 double precision,
    alpha_041 double precision,
    alpha_042 double precision,
    alpha_043 double precision,
    alpha_046 double precision,
    alpha_049 double precision,
    alpha_051 double precision,
    alpha_052 double precision,
    alpha_053 double precision,
    alpha_101 double precision,
    mega_alpha double precision
);


ALTER TABLE trading_os_pro.alpha_signals_daily OWNER TO postgres;

--
-- Name: dhan_quote_state; Type: TABLE; Schema: trading_os_pro; Owner: postgres
--

CREATE TABLE trading_os_pro.dhan_quote_state (
    instrument_key text NOT NULL,
    ltp numeric,
    ltq numeric,
    open numeric,
    high numeric,
    low numeric,
    close numeric,
    volume numeric,
    updated_at timestamp without time zone DEFAULT now()
);


ALTER TABLE trading_os_pro.dhan_quote_state OWNER TO postgres;

--
-- Name: feature_intraday; Type: TABLE; Schema: trading_os_pro; Owner: postgres
--

CREATE TABLE trading_os_pro.feature_intraday (
    instrument_key text NOT NULL,
    ts timestamp without time zone NOT NULL,
    price numeric,
    rsi numeric,
    vwap numeric,
    avg_volume numeric,
    volume numeric
);


ALTER TABLE trading_os_pro.feature_intraday OWNER TO postgres;

--
-- Name: instrument_master; Type: TABLE; Schema: trading_os_pro; Owner: postgres
--

CREATE TABLE trading_os_pro.instrument_master (
    instrument_key text NOT NULL,
    symbol text,
    name text
);


ALTER TABLE trading_os_pro.instrument_master OWNER TO postgres;

--
-- Name: ml_features; Type: TABLE; Schema: trading_os_pro; Owner: postgres
--

CREATE TABLE trading_os_pro.ml_features (
    id bigint NOT NULL,
    symbol text NOT NULL,
    signal_ts timestamp with time zone NOT NULL,
    balance_bars integer,
    expansion_ratio double precision,
    volume_burst double precision,
    close_position double precision,
    r_value double precision,
    balance_bucket integer,
    expansion_bucket integer,
    hour_ist integer,
    label_2r integer,
    r_multiple double precision,
    source text DEFAULT 'ep_ml_features_csv'::text,
    loaded_at timestamp with time zone DEFAULT now()
);


ALTER TABLE trading_os_pro.ml_features OWNER TO postgres;

--
-- Name: ml_features_id_seq; Type: SEQUENCE; Schema: trading_os_pro; Owner: postgres
--

CREATE SEQUENCE trading_os_pro.ml_features_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE trading_os_pro.ml_features_id_seq OWNER TO postgres;

--
-- Name: ml_features_id_seq; Type: SEQUENCE OWNED BY; Schema: trading_os_pro; Owner: postgres
--

ALTER SEQUENCE trading_os_pro.ml_features_id_seq OWNED BY trading_os_pro.ml_features.id;


--
-- Name: ohlc_1m; Type: TABLE; Schema: trading_os_pro; Owner: postgres
--

CREATE TABLE trading_os_pro.ohlc_1m (
    instrument_key text NOT NULL,
    ts timestamp without time zone NOT NULL,
    open numeric,
    high numeric,
    low numeric,
    close numeric,
    volume numeric
);


ALTER TABLE trading_os_pro.ohlc_1m OWNER TO postgres;

--
-- Name: ohlc_1m_replay; Type: TABLE; Schema: trading_os_pro; Owner: postgres
--

CREATE TABLE trading_os_pro.ohlc_1m_replay (
    instrument_key text NOT NULL,
    ts timestamp without time zone NOT NULL,
    open numeric,
    high numeric,
    low numeric,
    close numeric,
    volume numeric
);


ALTER TABLE trading_os_pro.ohlc_1m_replay OWNER TO postgres;

--
-- Name: orderbook_depth_30; Type: TABLE; Schema: trading_os_pro; Owner: postgres
--

CREATE TABLE trading_os_pro.orderbook_depth_30 (
    instrument_key text NOT NULL,
    ts timestamp without time zone,
    ltp numeric,
    ltq numeric,
    cp numeric,
    atp numeric,
    vtt numeric,
    tbq numeric,
    tsq numeric,
    bid_p1 numeric,
    bid_q1 numeric,
    ask_p1 numeric,
    ask_q1 numeric,
    bid_p2 numeric,
    bid_q2 numeric,
    ask_p2 numeric,
    ask_q2 numeric,
    bid_p3 numeric,
    bid_q3 numeric,
    ask_p3 numeric,
    ask_q3 numeric,
    bid_p4 numeric,
    bid_q4 numeric,
    ask_p4 numeric,
    ask_q4 numeric,
    bid_p5 numeric,
    bid_q5 numeric,
    ask_p5 numeric,
    ask_q5 numeric,
    bid_p6 numeric,
    bid_q6 numeric,
    ask_p6 numeric,
    ask_q6 numeric,
    bid_p7 numeric,
    bid_q7 numeric,
    ask_p7 numeric,
    ask_q7 numeric,
    bid_p8 numeric,
    bid_q8 numeric,
    ask_p8 numeric,
    ask_q8 numeric,
    bid_p9 numeric,
    bid_q9 numeric,
    ask_p9 numeric,
    ask_q9 numeric,
    bid_p10 numeric,
    bid_q10 numeric,
    ask_p10 numeric,
    ask_q10 numeric,
    bid_p11 numeric,
    bid_q11 numeric,
    ask_p11 numeric,
    ask_q11 numeric,
    bid_p12 numeric,
    bid_q12 numeric,
    ask_p12 numeric,
    ask_q12 numeric,
    bid_p13 numeric,
    bid_q13 numeric,
    ask_p13 numeric,
    ask_q13 numeric,
    bid_p14 numeric,
    bid_q14 numeric,
    ask_p14 numeric,
    ask_q14 numeric,
    bid_p15 numeric,
    bid_q15 numeric,
    ask_p15 numeric,
    ask_q15 numeric,
    bid_p16 numeric,
    bid_q16 numeric,
    ask_p16 numeric,
    ask_q16 numeric,
    bid_p17 numeric,
    bid_q17 numeric,
    ask_p17 numeric,
    ask_q17 numeric,
    bid_p18 numeric,
    bid_q18 numeric,
    ask_p18 numeric,
    ask_q18 numeric,
    bid_p19 numeric,
    bid_q19 numeric,
    ask_p19 numeric,
    ask_q19 numeric,
    bid_p20 numeric,
    bid_q20 numeric,
    ask_p20 numeric,
    ask_q20 numeric,
    bid_p21 numeric,
    bid_q21 numeric,
    ask_p21 numeric,
    ask_q21 numeric,
    bid_p22 numeric,
    bid_q22 numeric,
    ask_p22 numeric,
    ask_q22 numeric,
    bid_p23 numeric,
    bid_q23 numeric,
    ask_p23 numeric,
    ask_q23 numeric,
    bid_p24 numeric,
    bid_q24 numeric,
    ask_p24 numeric,
    ask_q24 numeric,
    bid_p25 numeric,
    bid_q25 numeric,
    ask_p25 numeric,
    ask_q25 numeric,
    bid_p26 numeric,
    bid_q26 numeric,
    ask_p26 numeric,
    ask_q26 numeric,
    bid_p27 numeric,
    bid_q27 numeric,
    ask_p27 numeric,
    ask_q27 numeric,
    bid_p28 numeric,
    bid_q28 numeric,
    ask_p28 numeric,
    ask_q28 numeric,
    bid_p29 numeric,
    bid_q29 numeric,
    ask_p29 numeric,
    ask_q29 numeric,
    bid_p30 numeric,
    bid_q30 numeric,
    ask_p30 numeric,
    ask_q30 numeric,
    updated_at timestamp without time zone DEFAULT now()
);


ALTER TABLE trading_os_pro.orderbook_depth_30 OWNER TO postgres;

--
-- Name: orderflow_1m; Type: TABLE; Schema: trading_os_pro; Owner: postgres
--

CREATE TABLE trading_os_pro.orderflow_1m (
    instrument_key text NOT NULL,
    ts timestamp without time zone NOT NULL,
    open numeric,
    high numeric,
    low numeric,
    close numeric,
    volume numeric,
    buy_volume numeric,
    sell_volume numeric,
    delta numeric,
    cumulative_delta numeric,
    volume_avg numeric,
    volume_ratio numeric,
    imbalance_ratio numeric,
    price_change_pct numeric,
    candle_range_pct numeric,
    body_pct numeric,
    absorption_score numeric,
    exhaustion_score numeric,
    imbalance_score numeric,
    breakout_score numeric,
    orderflow_score numeric,
    orderflow_label text,
    created_at timestamp without time zone DEFAULT now()
);


ALTER TABLE trading_os_pro.orderflow_1m OWNER TO postgres;

--
-- Name: orderflow_fusion_signals; Type: TABLE; Schema: trading_os_pro; Owner: postgres
--

CREATE TABLE trading_os_pro.orderflow_fusion_signals (
    instrument_key text NOT NULL,
    ts timestamp without time zone,
    absorption_signal text,
    spoof_signal text,
    liquidity_signal text,
    imbalance_signal text,
    fusion_score real,
    final_signal text,
    updated_at timestamp without time zone DEFAULT now()
);


ALTER TABLE trading_os_pro.orderflow_fusion_signals OWNER TO postgres;

--
-- Name: orderflow_signals; Type: TABLE; Schema: trading_os_pro; Owner: postgres
--

CREATE TABLE trading_os_pro.orderflow_signals (
    id bigint NOT NULL,
    instrument_key text NOT NULL,
    ts timestamp without time zone NOT NULL,
    signal_type text,
    orderflow_score numeric,
    delta numeric,
    imbalance_ratio numeric,
    volume_ratio numeric,
    close numeric,
    reason text,
    created_at timestamp without time zone DEFAULT now()
);


ALTER TABLE trading_os_pro.orderflow_signals OWNER TO postgres;

--
-- Name: orderflow_signals_depth30; Type: TABLE; Schema: trading_os_pro; Owner: postgres
--

CREATE TABLE trading_os_pro.orderflow_signals_depth30 (
    instrument_key text NOT NULL,
    ts timestamp without time zone NOT NULL,
    ltp real,
    bid_qty_5 bigint,
    ask_qty_5 bigint,
    bid_qty_10 bigint,
    ask_qty_10 bigint,
    bid_qty_30 bigint,
    ask_qty_30 bigint,
    imbalance_5 real,
    imbalance_10 real,
    imbalance_30 real,
    pressure_score real,
    signal text,
    updated_at timestamp without time zone DEFAULT now()
);


ALTER TABLE trading_os_pro.orderflow_signals_depth30 OWNER TO postgres;

--
-- Name: orderflow_signals_id_seq; Type: SEQUENCE; Schema: trading_os_pro; Owner: postgres
--

CREATE SEQUENCE trading_os_pro.orderflow_signals_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE trading_os_pro.orderflow_signals_id_seq OWNER TO postgres;

--
-- Name: orderflow_signals_id_seq; Type: SEQUENCE OWNED BY; Schema: trading_os_pro; Owner: postgres
--

ALTER SEQUENCE trading_os_pro.orderflow_signals_id_seq OWNED BY trading_os_pro.orderflow_signals.id;


--
-- Name: orders; Type: TABLE; Schema: trading_os_pro; Owner: postgres
--

CREATE TABLE trading_os_pro.orders (
    id bigint NOT NULL,
    instrument_key text NOT NULL,
    side text,
    price numeric,
    qty integer,
    status text,
    stop_loss numeric,
    target_price numeric,
    ts timestamp without time zone DEFAULT now()
);


ALTER TABLE trading_os_pro.orders OWNER TO postgres;

--
-- Name: orders_id_seq; Type: SEQUENCE; Schema: trading_os_pro; Owner: postgres
--

CREATE SEQUENCE trading_os_pro.orders_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE trading_os_pro.orders_id_seq OWNER TO postgres;

--
-- Name: orders_id_seq; Type: SEQUENCE OWNED BY; Schema: trading_os_pro; Owner: postgres
--

ALTER SEQUENCE trading_os_pro.orders_id_seq OWNED BY trading_os_pro.orders.id;


--
-- Name: positions; Type: TABLE; Schema: trading_os_pro; Owner: postgres
--

CREATE TABLE trading_os_pro.positions (
    instrument_key text NOT NULL,
    side text,
    avg_price numeric,
    qty integer,
    stop_loss numeric,
    target_price numeric,
    last_update timestamp without time zone DEFAULT now()
);


ALTER TABLE trading_os_pro.positions OWNER TO postgres;

--
-- Name: signal_scores; Type: TABLE; Schema: trading_os_pro; Owner: postgres
--

CREATE TABLE trading_os_pro.signal_scores (
    instrument_key text NOT NULL,
    ts timestamp without time zone NOT NULL,
    final_score numeric,
    rank integer
);


ALTER TABLE trading_os_pro.signal_scores OWNER TO postgres;

--
-- Name: signals; Type: TABLE; Schema: trading_os_pro; Owner: postgres
--

CREATE TABLE trading_os_pro.signals (
    instrument_key text NOT NULL,
    ts timestamp without time zone NOT NULL,
    signal text,
    direction text,
    strength numeric,
    score numeric,
    price numeric,
    created_at timestamp without time zone DEFAULT now()
);


ALTER TABLE trading_os_pro.signals OWNER TO postgres;

--
-- Name: spoof_signals_depth30; Type: TABLE; Schema: trading_os_pro; Owner: postgres
--

CREATE TABLE trading_os_pro.spoof_signals_depth30 (
    instrument_key text NOT NULL,
    ts timestamp without time zone,
    signal text,
    score real,
    updated_at timestamp without time zone DEFAULT now()
);


ALTER TABLE trading_os_pro.spoof_signals_depth30 OWNER TO postgres;

--
-- Name: stacked_liquidity_signals_depth30; Type: TABLE; Schema: trading_os_pro; Owner: postgres
--

CREATE TABLE trading_os_pro.stacked_liquidity_signals_depth30 (
    instrument_key text NOT NULL,
    ts timestamp without time zone,
    signal text,
    score real,
    updated_at timestamp without time zone DEFAULT now()
);


ALTER TABLE trading_os_pro.stacked_liquidity_signals_depth30 OWNER TO postgres;

--
-- Name: strategy_config; Type: TABLE; Schema: trading_os_pro; Owner: postgres
--

CREATE TABLE trading_os_pro.strategy_config (
    id bigint NOT NULL,
    min_score numeric,
    blocked_symbols text[],
    created_at timestamp without time zone DEFAULT now()
);


ALTER TABLE trading_os_pro.strategy_config OWNER TO postgres;

--
-- Name: strategy_config_id_seq; Type: SEQUENCE; Schema: trading_os_pro; Owner: postgres
--

CREATE SEQUENCE trading_os_pro.strategy_config_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE trading_os_pro.strategy_config_id_seq OWNER TO postgres;

--
-- Name: strategy_config_id_seq; Type: SEQUENCE OWNED BY; Schema: trading_os_pro; Owner: postgres
--

ALTER SEQUENCE trading_os_pro.strategy_config_id_seq OWNED BY trading_os_pro.strategy_config.id;


--
-- Name: trade_cooldown; Type: TABLE; Schema: trading_os_pro; Owner: postgres
--

CREATE TABLE trading_os_pro.trade_cooldown (
    instrument_key text NOT NULL,
    last_trade_ts timestamp without time zone NOT NULL
);


ALTER TABLE trading_os_pro.trade_cooldown OWNER TO postgres;

--
-- Name: trade_outcomes; Type: TABLE; Schema: trading_os_pro; Owner: postgres
--

CREATE TABLE trading_os_pro.trade_outcomes (
    id bigint NOT NULL,
    instrument_key text,
    symbol text,
    name text,
    side text,
    qty integer,
    entry_price numeric,
    exit_price numeric,
    pnl numeric,
    pnl_pct numeric,
    exit_reason text,
    entry_ts timestamp without time zone,
    exit_ts timestamp without time zone,
    created_at timestamp without time zone DEFAULT now()
);


ALTER TABLE trading_os_pro.trade_outcomes OWNER TO postgres;

--
-- Name: trade_outcomes_id_seq; Type: SEQUENCE; Schema: trading_os_pro; Owner: postgres
--

CREATE SEQUENCE trading_os_pro.trade_outcomes_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE trading_os_pro.trade_outcomes_id_seq OWNER TO postgres;

--
-- Name: trade_outcomes_id_seq; Type: SEQUENCE OWNED BY; Schema: trading_os_pro; Owner: postgres
--

ALTER SEQUENCE trading_os_pro.trade_outcomes_id_seq OWNED BY trading_os_pro.trade_outcomes.id;


--
-- Name: trade_signals; Type: TABLE; Schema: trading_os_pro; Owner: postgres
--

CREATE TABLE trading_os_pro.trade_signals (
    id bigint NOT NULL,
    instrument_key text NOT NULL,
    ts timestamp without time zone NOT NULL,
    signal text NOT NULL,
    entry numeric,
    stop_loss numeric,
    target numeric,
    qty integer,
    confidence numeric,
    rank integer,
    final_score numeric,
    reason text,
    created_at timestamp without time zone DEFAULT now()
);


ALTER TABLE trading_os_pro.trade_signals OWNER TO postgres;

--
-- Name: trade_signals_id_seq; Type: SEQUENCE; Schema: trading_os_pro; Owner: postgres
--

CREATE SEQUENCE trading_os_pro.trade_signals_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE trading_os_pro.trade_signals_id_seq OWNER TO postgres;

--
-- Name: trade_signals_id_seq; Type: SEQUENCE OWNED BY; Schema: trading_os_pro; Owner: postgres
--

ALTER SEQUENCE trading_os_pro.trade_signals_id_seq OWNED BY trading_os_pro.trade_signals.id;


--
-- Name: upstox_ltpc_state; Type: TABLE; Schema: trading_os_pro; Owner: postgres
--

CREATE TABLE trading_os_pro.upstox_ltpc_state (
    instrument_key text NOT NULL,
    ts timestamp without time zone,
    ltp numeric,
    ltq numeric,
    cp numeric,
    atp numeric,
    vtt numeric,
    tbq numeric,
    tsq numeric,
    updated_at timestamp without time zone DEFAULT now()
);


ALTER TABLE trading_os_pro.upstox_ltpc_state OWNER TO postgres;

--
-- Name: ml_features id; Type: DEFAULT; Schema: trading_os_pro; Owner: postgres
--

ALTER TABLE ONLY trading_os_pro.ml_features ALTER COLUMN id SET DEFAULT nextval('trading_os_pro.ml_features_id_seq'::regclass);


--
-- Name: orderflow_signals id; Type: DEFAULT; Schema: trading_os_pro; Owner: postgres
--

ALTER TABLE ONLY trading_os_pro.orderflow_signals ALTER COLUMN id SET DEFAULT nextval('trading_os_pro.orderflow_signals_id_seq'::regclass);


--
-- Name: orders id; Type: DEFAULT; Schema: trading_os_pro; Owner: postgres
--

ALTER TABLE ONLY trading_os_pro.orders ALTER COLUMN id SET DEFAULT nextval('trading_os_pro.orders_id_seq'::regclass);


--
-- Name: strategy_config id; Type: DEFAULT; Schema: trading_os_pro; Owner: postgres
--

ALTER TABLE ONLY trading_os_pro.strategy_config ALTER COLUMN id SET DEFAULT nextval('trading_os_pro.strategy_config_id_seq'::regclass);


--
-- Name: trade_outcomes id; Type: DEFAULT; Schema: trading_os_pro; Owner: postgres
--

ALTER TABLE ONLY trading_os_pro.trade_outcomes ALTER COLUMN id SET DEFAULT nextval('trading_os_pro.trade_outcomes_id_seq'::regclass);


--
-- Name: trade_signals id; Type: DEFAULT; Schema: trading_os_pro; Owner: postgres
--

ALTER TABLE ONLY trading_os_pro.trade_signals ALTER COLUMN id SET DEFAULT nextval('trading_os_pro.trade_signals_id_seq'::regclass);


--
-- Name: absorption_signals_depth30 absorption_signals_depth30_pkey; Type: CONSTRAINT; Schema: trading_os_pro; Owner: postgres
--

ALTER TABLE ONLY trading_os_pro.absorption_signals_depth30
    ADD CONSTRAINT absorption_signals_depth30_pkey PRIMARY KEY (instrument_key);


--
-- Name: alpha_signals_daily alpha_signals_daily_pkey; Type: CONSTRAINT; Schema: trading_os_pro; Owner: postgres
--

ALTER TABLE ONLY trading_os_pro.alpha_signals_daily
    ADD CONSTRAINT alpha_signals_daily_pkey PRIMARY KEY (ts, symbol);


--
-- Name: dhan_quote_state dhan_quote_state_pkey; Type: CONSTRAINT; Schema: trading_os_pro; Owner: postgres
--

ALTER TABLE ONLY trading_os_pro.dhan_quote_state
    ADD CONSTRAINT dhan_quote_state_pkey PRIMARY KEY (instrument_key);


--
-- Name: feature_intraday feature_intraday_pkey; Type: CONSTRAINT; Schema: trading_os_pro; Owner: postgres
--

ALTER TABLE ONLY trading_os_pro.feature_intraday
    ADD CONSTRAINT feature_intraday_pkey PRIMARY KEY (instrument_key, ts);


--
-- Name: instrument_master instrument_master_pkey; Type: CONSTRAINT; Schema: trading_os_pro; Owner: postgres
--

ALTER TABLE ONLY trading_os_pro.instrument_master
    ADD CONSTRAINT instrument_master_pkey PRIMARY KEY (instrument_key);


--
-- Name: ml_features ml_features_pkey; Type: CONSTRAINT; Schema: trading_os_pro; Owner: postgres
--

ALTER TABLE ONLY trading_os_pro.ml_features
    ADD CONSTRAINT ml_features_pkey PRIMARY KEY (id);


--
-- Name: ohlc_1m ohlc_1m_pkey; Type: CONSTRAINT; Schema: trading_os_pro; Owner: postgres
--

ALTER TABLE ONLY trading_os_pro.ohlc_1m
    ADD CONSTRAINT ohlc_1m_pkey PRIMARY KEY (instrument_key, ts);


--
-- Name: ohlc_1m_replay ohlc_1m_replay_pkey; Type: CONSTRAINT; Schema: trading_os_pro; Owner: postgres
--

ALTER TABLE ONLY trading_os_pro.ohlc_1m_replay
    ADD CONSTRAINT ohlc_1m_replay_pkey PRIMARY KEY (instrument_key, ts);


--
-- Name: orderbook_depth_30 orderbook_depth_30_pkey; Type: CONSTRAINT; Schema: trading_os_pro; Owner: postgres
--

ALTER TABLE ONLY trading_os_pro.orderbook_depth_30
    ADD CONSTRAINT orderbook_depth_30_pkey PRIMARY KEY (instrument_key);


--
-- Name: orderflow_1m orderflow_1m_pkey; Type: CONSTRAINT; Schema: trading_os_pro; Owner: postgres
--

ALTER TABLE ONLY trading_os_pro.orderflow_1m
    ADD CONSTRAINT orderflow_1m_pkey PRIMARY KEY (instrument_key, ts);


--
-- Name: orderflow_fusion_signals orderflow_fusion_signals_pkey; Type: CONSTRAINT; Schema: trading_os_pro; Owner: postgres
--

ALTER TABLE ONLY trading_os_pro.orderflow_fusion_signals
    ADD CONSTRAINT orderflow_fusion_signals_pkey PRIMARY KEY (instrument_key);


--
-- Name: orderflow_signals_depth30 orderflow_signals_depth30_pkey; Type: CONSTRAINT; Schema: trading_os_pro; Owner: postgres
--

ALTER TABLE ONLY trading_os_pro.orderflow_signals_depth30
    ADD CONSTRAINT orderflow_signals_depth30_pkey PRIMARY KEY (instrument_key);


--
-- Name: orderflow_signals orderflow_signals_instrument_key_ts_signal_type_key; Type: CONSTRAINT; Schema: trading_os_pro; Owner: postgres
--

ALTER TABLE ONLY trading_os_pro.orderflow_signals
    ADD CONSTRAINT orderflow_signals_instrument_key_ts_signal_type_key UNIQUE (instrument_key, ts, signal_type);


--
-- Name: orderflow_signals orderflow_signals_pkey; Type: CONSTRAINT; Schema: trading_os_pro; Owner: postgres
--

ALTER TABLE ONLY trading_os_pro.orderflow_signals
    ADD CONSTRAINT orderflow_signals_pkey PRIMARY KEY (id);


--
-- Name: orders orders_pkey; Type: CONSTRAINT; Schema: trading_os_pro; Owner: postgres
--

ALTER TABLE ONLY trading_os_pro.orders
    ADD CONSTRAINT orders_pkey PRIMARY KEY (id);


--
-- Name: positions positions_pkey; Type: CONSTRAINT; Schema: trading_os_pro; Owner: postgres
--

ALTER TABLE ONLY trading_os_pro.positions
    ADD CONSTRAINT positions_pkey PRIMARY KEY (instrument_key);


--
-- Name: signal_scores signal_scores_pkey; Type: CONSTRAINT; Schema: trading_os_pro; Owner: postgres
--

ALTER TABLE ONLY trading_os_pro.signal_scores
    ADD CONSTRAINT signal_scores_pkey PRIMARY KEY (instrument_key, ts);


--
-- Name: signals signals_pkey; Type: CONSTRAINT; Schema: trading_os_pro; Owner: postgres
--

ALTER TABLE ONLY trading_os_pro.signals
    ADD CONSTRAINT signals_pkey PRIMARY KEY (instrument_key, ts);


--
-- Name: spoof_signals_depth30 spoof_signals_depth30_pkey; Type: CONSTRAINT; Schema: trading_os_pro; Owner: postgres
--

ALTER TABLE ONLY trading_os_pro.spoof_signals_depth30
    ADD CONSTRAINT spoof_signals_depth30_pkey PRIMARY KEY (instrument_key);


--
-- Name: stacked_liquidity_signals_depth30 stacked_liquidity_signals_depth30_pkey; Type: CONSTRAINT; Schema: trading_os_pro; Owner: postgres
--

ALTER TABLE ONLY trading_os_pro.stacked_liquidity_signals_depth30
    ADD CONSTRAINT stacked_liquidity_signals_depth30_pkey PRIMARY KEY (instrument_key);


--
-- Name: strategy_config strategy_config_pkey; Type: CONSTRAINT; Schema: trading_os_pro; Owner: postgres
--

ALTER TABLE ONLY trading_os_pro.strategy_config
    ADD CONSTRAINT strategy_config_pkey PRIMARY KEY (id);


--
-- Name: trade_cooldown trade_cooldown_pkey; Type: CONSTRAINT; Schema: trading_os_pro; Owner: postgres
--

ALTER TABLE ONLY trading_os_pro.trade_cooldown
    ADD CONSTRAINT trade_cooldown_pkey PRIMARY KEY (instrument_key);


--
-- Name: trade_outcomes trade_outcomes_pkey; Type: CONSTRAINT; Schema: trading_os_pro; Owner: postgres
--

ALTER TABLE ONLY trading_os_pro.trade_outcomes
    ADD CONSTRAINT trade_outcomes_pkey PRIMARY KEY (id);


--
-- Name: trade_signals trade_signals_pkey; Type: CONSTRAINT; Schema: trading_os_pro; Owner: postgres
--

ALTER TABLE ONLY trading_os_pro.trade_signals
    ADD CONSTRAINT trade_signals_pkey PRIMARY KEY (id);


--
-- Name: upstox_ltpc_state upstox_ltpc_state_pkey; Type: CONSTRAINT; Schema: trading_os_pro; Owner: postgres
--

ALTER TABLE ONLY trading_os_pro.upstox_ltpc_state
    ADD CONSTRAINT upstox_ltpc_state_pkey PRIMARY KEY (instrument_key);


--
-- Name: idx_alpha_signals_symbol; Type: INDEX; Schema: trading_os_pro; Owner: postgres
--

CREATE INDEX idx_alpha_signals_symbol ON trading_os_pro.alpha_signals_daily USING btree (symbol);


--
-- Name: idx_alpha_signals_ts; Type: INDEX; Schema: trading_os_pro; Owner: postgres
--

CREATE INDEX idx_alpha_signals_ts ON trading_os_pro.alpha_signals_daily USING btree (ts);


--
-- Name: idx_feature_intraday_instrument; Type: INDEX; Schema: trading_os_pro; Owner: postgres
--

CREATE INDEX idx_feature_intraday_instrument ON trading_os_pro.feature_intraday USING btree (instrument_key);


--
-- Name: idx_feature_intraday_ts; Type: INDEX; Schema: trading_os_pro; Owner: postgres
--

CREATE INDEX idx_feature_intraday_ts ON trading_os_pro.feature_intraday USING btree (ts);


--
-- Name: idx_ml_features_label; Type: INDEX; Schema: trading_os_pro; Owner: postgres
--

CREATE INDEX idx_ml_features_label ON trading_os_pro.ml_features USING btree (label_2r);


--
-- Name: idx_ml_features_r_multiple; Type: INDEX; Schema: trading_os_pro; Owner: postgres
--

CREATE INDEX idx_ml_features_r_multiple ON trading_os_pro.ml_features USING btree (r_multiple);


--
-- Name: idx_ml_features_symbol_ts; Type: INDEX; Schema: trading_os_pro; Owner: postgres
--

CREATE INDEX idx_ml_features_symbol_ts ON trading_os_pro.ml_features USING btree (symbol, signal_ts);


--
-- Name: idx_ohlc_1m_instrument; Type: INDEX; Schema: trading_os_pro; Owner: postgres
--

CREATE INDEX idx_ohlc_1m_instrument ON trading_os_pro.ohlc_1m USING btree (instrument_key);


--
-- Name: idx_ohlc_1m_replay_instrument; Type: INDEX; Schema: trading_os_pro; Owner: postgres
--

CREATE INDEX idx_ohlc_1m_replay_instrument ON trading_os_pro.ohlc_1m_replay USING btree (instrument_key);


--
-- Name: idx_ohlc_1m_replay_ts; Type: INDEX; Schema: trading_os_pro; Owner: postgres
--

CREATE INDEX idx_ohlc_1m_replay_ts ON trading_os_pro.ohlc_1m_replay USING btree (ts);


--
-- Name: idx_ohlc_1m_ts; Type: INDEX; Schema: trading_os_pro; Owner: postgres
--

CREATE INDEX idx_ohlc_1m_ts ON trading_os_pro.ohlc_1m USING btree (ts);


--
-- Name: idx_orders_instrument; Type: INDEX; Schema: trading_os_pro; Owner: postgres
--

CREATE INDEX idx_orders_instrument ON trading_os_pro.orders USING btree (instrument_key);


--
-- Name: idx_orders_ts; Type: INDEX; Schema: trading_os_pro; Owner: postgres
--

CREATE INDEX idx_orders_ts ON trading_os_pro.orders USING btree (ts);


--
-- Name: idx_positions_side; Type: INDEX; Schema: trading_os_pro; Owner: postgres
--

CREATE INDEX idx_positions_side ON trading_os_pro.positions USING btree (side);


--
-- Name: idx_signal_scores_rank; Type: INDEX; Schema: trading_os_pro; Owner: postgres
--

CREATE INDEX idx_signal_scores_rank ON trading_os_pro.signal_scores USING btree (rank);


--
-- Name: idx_signals_direction; Type: INDEX; Schema: trading_os_pro; Owner: postgres
--

CREATE INDEX idx_signals_direction ON trading_os_pro.signals USING btree (direction);


--
-- Name: idx_signals_ts; Type: INDEX; Schema: trading_os_pro; Owner: postgres
--

CREATE INDEX idx_signals_ts ON trading_os_pro.signals USING btree (ts);


--
-- Name: idx_strategy_config_created; Type: INDEX; Schema: trading_os_pro; Owner: postgres
--

CREATE INDEX idx_strategy_config_created ON trading_os_pro.strategy_config USING btree (created_at);


--
-- Name: idx_trade_outcomes_created; Type: INDEX; Schema: trading_os_pro; Owner: postgres
--

CREATE INDEX idx_trade_outcomes_created ON trading_os_pro.trade_outcomes USING btree (created_at);


--
-- Name: idx_trade_outcomes_instrument; Type: INDEX; Schema: trading_os_pro; Owner: postgres
--

CREATE INDEX idx_trade_outcomes_instrument ON trading_os_pro.trade_outcomes USING btree (instrument_key);


--
-- Name: idx_trade_outcomes_pnl; Type: INDEX; Schema: trading_os_pro; Owner: postgres
--

CREATE INDEX idx_trade_outcomes_pnl ON trading_os_pro.trade_outcomes USING btree (pnl);


--
-- Name: idx_trade_outcomes_symbol; Type: INDEX; Schema: trading_os_pro; Owner: postgres
--

CREATE INDEX idx_trade_outcomes_symbol ON trading_os_pro.trade_outcomes USING btree (symbol);


--
-- Name: idx_trade_signals_key_ts; Type: INDEX; Schema: trading_os_pro; Owner: postgres
--

CREATE INDEX idx_trade_signals_key_ts ON trading_os_pro.trade_signals USING btree (instrument_key, ts DESC);


--
-- Name: idx_trade_signals_ts; Type: INDEX; Schema: trading_os_pro; Owner: postgres
--

CREATE INDEX idx_trade_signals_ts ON trading_os_pro.trade_signals USING btree (ts DESC);


--
-- Name: idx_upstox_ltpc_state_updated_at; Type: INDEX; Schema: trading_os_pro; Owner: postgres
--

CREATE INDEX idx_upstox_ltpc_state_updated_at ON trading_os_pro.upstox_ltpc_state USING btree (updated_at DESC);


--
-- PostgreSQL database dump complete
--

\unrestrict 6TWc9nYLJfTgqDGVfXPFh03Jo6Hc9p6ggmpzbc1rglhhuE4JQtAgoWfmnz6hOyw

