--
-- PostgreSQL database dump
--

\restrict pSUdhSP1jXhETXjDd2aNvi0qIuiRFfLGWBaC2VT3dEka2qeuVkUUzuIs9nK1qNa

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
-- Name: orderbook_depth_30 orderbook_depth_30_pkey; Type: CONSTRAINT; Schema: trading_os_pro; Owner: postgres
--

ALTER TABLE ONLY trading_os_pro.orderbook_depth_30
    ADD CONSTRAINT orderbook_depth_30_pkey PRIMARY KEY (instrument_key);


--
-- Name: upstox_ltpc_state upstox_ltpc_state_pkey; Type: CONSTRAINT; Schema: trading_os_pro; Owner: postgres
--

ALTER TABLE ONLY trading_os_pro.upstox_ltpc_state
    ADD CONSTRAINT upstox_ltpc_state_pkey PRIMARY KEY (instrument_key);


--
-- Name: idx_upstox_ltpc_state_updated_at; Type: INDEX; Schema: trading_os_pro; Owner: postgres
--

CREATE INDEX idx_upstox_ltpc_state_updated_at ON trading_os_pro.upstox_ltpc_state USING btree (updated_at DESC);


--
-- PostgreSQL database dump complete
--

\unrestrict pSUdhSP1jXhETXjDd2aNvi0qIuiRFfLGWBaC2VT3dEka2qeuVkUUzuIs9nK1qNa

