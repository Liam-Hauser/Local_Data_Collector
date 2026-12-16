--
-- PostgreSQL database dump
--

\restrict 6EynJL5DACeXRuMBs3YSqbeXBkDYjhzQVevA5GFuLas1x6UE1xUIgNsFmWvD9Ma

-- Dumped from database version 17.6
-- Dumped by pg_dump version 17.6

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

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: option_eod_entries; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.option_eod_entries (
    option_eod_id integer NOT NULL,
    date timestamp without time zone NOT NULL,
    last_trade_date timestamp without time zone,
    underlying_ticker character varying,
    strike double precision,
    expiration timestamp without time zone,
    open double precision,
    close double precision,
    high double precision,
    low double precision,
    ask double precision,
    ask_exchange double precision,
    ask_size integer,
    ask_condition integer,
    bid double precision,
    bid_exchange double precision,
    bid_size integer,
    bid_condition integer,
    count integer,
    volume double precision,
    "right" character varying
);


--
-- Name: option_eod_entries_option_eod_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.option_eod_entries_option_eod_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: option_eod_entries_option_eod_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.option_eod_entries_option_eod_id_seq OWNED BY public.option_eod_entries.option_eod_id;


--
-- Name: option_eod_entries option_eod_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.option_eod_entries ALTER COLUMN option_eod_id SET DEFAULT nextval('public.option_eod_entries_option_eod_id_seq'::regclass);


--
-- Name: option_eod_entries option_eod_entries_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.option_eod_entries
    ADD CONSTRAINT option_eod_entries_pkey PRIMARY KEY (option_eod_id, date);


--
-- Name: option_eod_entries uix_underlying_strike_exp_date_right; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.option_eod_entries
    ADD CONSTRAINT uix_underlying_strike_exp_date_right UNIQUE (underlying_ticker, strike, expiration, date, "right");


--
-- Name: idx_option_eod_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_option_eod_date ON public.option_eod_entries USING btree (date);


--
-- Name: idx_option_eod_expiration; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_option_eod_expiration ON public.option_eod_entries USING btree (expiration);


--
-- Name: idx_option_eod_expiration_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_option_eod_expiration_date ON public.option_eod_entries USING btree (expiration, date);


--
-- Name: idx_option_eod_expiration_strike_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_option_eod_expiration_strike_date ON public.option_eod_entries USING btree (expiration, strike, date);


--
-- Name: idx_option_eod_last_trade_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_option_eod_last_trade_date ON public.option_eod_entries USING btree (last_trade_date);


--
-- Name: idx_option_eod_right; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_option_eod_right ON public.option_eod_entries USING btree ("right");


--
-- Name: idx_option_eod_right_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_option_eod_right_date ON public.option_eod_entries USING btree ("right", date);


--
-- Name: idx_option_eod_strike; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_option_eod_strike ON public.option_eod_entries USING btree (strike);


--
-- Name: idx_option_eod_strike_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_option_eod_strike_date ON public.option_eod_entries USING btree (strike, date);


--
-- Name: idx_option_eod_strike_expiration; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_option_eod_strike_expiration ON public.option_eod_entries USING btree (strike, expiration);


--
-- Name: idx_option_eod_underlying_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_option_eod_underlying_date ON public.option_eod_entries USING btree (underlying_ticker, date);


--
-- Name: idx_option_eod_underlying_expiration; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_option_eod_underlying_expiration ON public.option_eod_entries USING btree (underlying_ticker, expiration);


--
-- Name: idx_option_eod_underlying_expiration_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_option_eod_underlying_expiration_date ON public.option_eod_entries USING btree (underlying_ticker, expiration, date);


--
-- Name: idx_option_eod_underlying_right; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_option_eod_underlying_right ON public.option_eod_entries USING btree (underlying_ticker, "right");


--
-- Name: idx_option_eod_underlying_strike; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_option_eod_underlying_strike ON public.option_eod_entries USING btree (underlying_ticker, strike);


--
-- Name: idx_option_eod_underlying_ticker; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_option_eod_underlying_ticker ON public.option_eod_entries USING btree (underlying_ticker);


--
-- Name: option_eod_entries ts_insert_blocker; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER ts_insert_blocker BEFORE INSERT ON public.option_eod_entries FOR EACH ROW EXECUTE FUNCTION _timescaledb_functions.insert_blocker();


--
-- PostgreSQL database dump complete
--

\unrestrict 6EynJL5DACeXRuMBs3YSqbeXBkDYjhzQVevA5GFuLas1x6UE1xUIgNsFmWvD9Ma

