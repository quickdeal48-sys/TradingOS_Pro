# Database Tables Memory

Generated: 2026-05-23 19:14:35 IST

## Schemas

- `public`
- `trading_os_pro`

## Tables

| Schema | Table | Rows | Latest Timestamp | Notes |
|---|---|---:|---|---|
| `public` | `backfill_checkpoint` | 1 | None |  |
| `public` | `bse_cash_eod` | 9700651 | None |  |
| `public` | `dhan_quote_state` | 2114 | 2026-05-07 10:01:25.415396+00:00 |  |
| `public` | `eod_vwap_delivery` | 5246016 | None |  |
| `public` | `eq_1m` | 0 | None |  |
| `public` | `eq_daily` | 12185 | None |  |
| `public` | `eq_eod` | 12185 | 2026-05-15 00:00:00 |  |
| `public` | `equity_adjusted_daily` | 6305204 | None |  |
| `public` | `fno_universe` | 205 | 2026-03-31 16:06:16.300996 |  |
| `public` | `fo_ltp` | 103400 | 2026-04-05 10:37:00 |  |
| `public` | `index_daily` | 200129 | None |  |
| `public` | `instrument_master` | 8134 | 2026-05-11 01:32:38.868132 |  |
| `public` | `mcx_eod` | 14106108 | None |  |
| `public` | `nse_cash_eod` | 5437300 | None |  |
| `public` | `nse_equity_1m_clean` | 644672345 | 2026-05-12 15:29:00 |  |
| `public` | `nse_fo_eod` | 49637391 | None |  |
| `public` | `ohlc_1d_nse` | 12185 | 2026-05-15 |  |
| `public` | `ohlc_1m` | 5 | 2026-04-23 02:23:11.726602 |  |
| `public` | `ohlc_eod` | 15069553 | None |  |
| `public` | `ohlc_intraday` | 523861444 | 2026-05-11 15:29:00 |  |
| `public` | `quote_cycle_all` | 0 | None |  |
| `public` | `test_connection` | 1 | 2026-03-30 11:30:43.245366 |  |
| `trading_os_pro` | `absorption_signals_depth30` | 8 | 2026-05-19 15:59:42.168641 |  |
| `trading_os_pro` | `dhan_quote_state` | 4789 | 2026-05-22 11:30:40.553350 |  |
| `trading_os_pro` | `feature_intraday` | 4045343 | 2026-05-21 13:57:00 |  |
| `trading_os_pro` | `instrument_master` | 2133 | None |  |
| `trading_os_pro` | `ml_features` | 151014 | None |  |
| `trading_os_pro` | `ohlc_1m` | 4369603 | 2026-05-22 15:28:00 |  |
| `trading_os_pro` | `ohlc_1m_replay` | 58292 | 2026-04-24 09:59:00 |  |
| `trading_os_pro` | `orderbook_depth_30` | 71 | 2026-05-21 16:44:59.539345 |  |
| `trading_os_pro` | `orderflow_1m` | 492298 | 2026-05-21 14:09:00 |  |
| `trading_os_pro` | `orderflow_fusion_signals` | 8 | 2026-05-19 15:59:59.895507 |  |
| `trading_os_pro` | `orderflow_signals` | 8 | 2026-05-19 14:03:26.237153 |  |
| `trading_os_pro` | `orderflow_signals_depth30` | 8 | 2026-05-19 15:59:59.895507 |  |
| `trading_os_pro` | `orders` | 331 | 2026-05-01 18:04:48.555341 |  |
| `trading_os_pro` | `positions` | 0 | None |  |
| `trading_os_pro` | `raw_ticks` | 0 | None |  |
| `trading_os_pro` | `risk_state` | 60 | 2026-04-27 08:29:47.930873 |  |
| `trading_os_pro` | `signal_scores` | 7531 | 2026-05-22 15:28:00 |  |
| `trading_os_pro` | `signals` | 7361 | 2026-05-21 14:09:00 |  |
| `trading_os_pro` | `spoof_signals_depth30` | 8 | 2026-05-19 15:31:00.197504 |  |
| `trading_os_pro` | `stacked_liquidity_signals_depth30` | 5 | 2026-05-19 15:28:53.155239 |  |
| `trading_os_pro` | `strategy_config` | 1 | 2026-04-27 17:03:29.153956 |  |
| `trading_os_pro` | `trade_cooldown` | 24 | None |  |
| `trading_os_pro` | `trade_exits` | 17 | 2026-04-27 09:24:11.552757 |  |
| `trading_os_pro` | `trade_outcomes` | 231187 | 2026-05-08 03:45:14.681639 |  |
| `trading_os_pro` | `trade_signals` | 30 | 2026-05-22 18:16:58.338745 |  |
| `trading_os_pro` | `trailing_state` | 5 | None |  |
| `trading_os_pro` | `upstox_ltpc_state` | 2657 | 2026-05-21 16:44:59.539338 |  |

## Indexes

- `public.backfill_checkpoint` → `backfill_checkpoint_pkey`
- `public.bse_cash_eod` → `bse_cash_eod_pkey`
- `public.bse_cash_eod` → `idx_bse_code`
- `public.bse_cash_eod` → `idx_bse_name`
- `public.bse_cash_eod` → `idx_bse_trade_date`
- `public.dhan_quote_state` → `dhan_quote_state_pkey`
- `public.eod_vwap_delivery` → `eod_vwap_delivery_pkey`
- `public.eod_vwap_delivery` → `idx_eod_vwap_deliverable`
- `public.eod_vwap_delivery` → `idx_eod_vwap_symbol`
- `public.eod_vwap_delivery` → `idx_eod_vwap_trade_date`
- `public.eq_5m` → `eq_5m_symbol_ts_idx`
- `public.eq_daily` → `eq_daily_pkey`
- `public.eq_eod` → `eq_eod_pkey`
- `public.equity_adjusted_daily` → `equity_adjusted_daily_pkey`
- `public.equity_adjusted_daily` → `idx_eq_adj_symbol`
- `public.equity_adjusted_daily` → `idx_eq_adj_trade_date`
- `public.fno_universe` → `fno_universe_pkey`
- `public.fo_ltp` → `fo_ltp_pkey`
- `public.fo_ltp` → `idx_fo_ltp_symbol_ts`
- `public.index_daily` → `idx_index_daily_date`
- `public.index_daily` → `idx_index_daily_name`
- `public.index_daily` → `index_daily_pkey`
- `public.instrument_master` → `idx_im_bse`
- `public.instrument_master` → `idx_im_dhan`
- `public.instrument_master` → `idx_im_isin`
- `public.instrument_master` → `idx_im_symbol`
- `public.instrument_master` → `idx_im_upstox`
- `public.instrument_master` → `idx_instrument_master_contract`
- `public.instrument_master` → `idx_instrument_master_exchange_segment`
- `public.instrument_master` → `idx_instrument_master_isin`
- `public.instrument_master` → `idx_instrument_master_symbol`
- `public.instrument_master` → `instrument_master_pkey`
- `public.instrument_master` → `uq_instrument_symbol_isin`
- `public.mcx_eod` → `idx_mcx_expiry`
- `public.mcx_eod` → `idx_mcx_oi`
- `public.mcx_eod` → `idx_mcx_symbol`
- `public.mcx_eod` → `idx_mcx_trade_date`
- `public.mcx_eod` → `mcx_eod_pkey`
- `public.nse_cash_eod` → `idx_nse_cash_eod_date`
- `public.nse_cash_eod` → `idx_nse_cash_eod_isin`
- `public.nse_cash_eod` → `idx_nse_cash_eod_symbol`
- `public.nse_cash_eod` → `nse_cash_eod_pkey`
- `public.nse_equity_1m_clean` → `idx_nse_equity_1m_clean_instrument_key`
- `public.nse_equity_1m_clean` → `idx_nse_equity_1m_clean_instrument_ts`
- `public.nse_equity_1m_clean` → `idx_nse_equity_1m_clean_symbol_ts`
- `public.nse_equity_1m_clean` → `idx_nse_equity_1m_clean_ts`
- `public.nse_equity_1m_clean` → `nse_equity_1m_clean_pkey`
- `public.nse_fo_eod` → `idx_nse_fo_expiry`
- `public.nse_fo_eod` → `idx_nse_fo_open_int`
- `public.nse_fo_eod` → `idx_nse_fo_symbol`
- `public.nse_fo_eod` → `idx_nse_fo_trade_date`
- `public.nse_fo_eod` → `nse_fo_eod_pkey`
- `public.ohlc_1d_nse` → `ohlc_1d_nse_pkey`
- `public.ohlc_1m` → `idx_ohlc_1m_unique_key_ts`
- `public.ohlc_1m` → `ohlc_1m_pkey`
- `public.ohlc_eod` → `ohlc_eod_pkey`
- `public.ohlc_intraday` → `idx_ohlc_intraday_symbol_ts`
- `public.ohlc_intraday` → `idx_ohlc_intraday_ts_brin`
- `public.ohlc_intraday` → `ohlc_intraday_pkey`
- `public.ohlc_intraday` → `ohlc_intraday_ts_idx`
- `public.test_connection` → `test_connection_pkey`
- `trading_os_pro.absorption_signals_depth30` → `absorption_signals_depth30_pkey`
- `trading_os_pro.dhan_quote_state` → `dhan_quote_state_pkey`
- `trading_os_pro.dhan_quote_state` → `idx_trading_os_pro_dhan_quote_state_last_ts`
- `trading_os_pro.feature_intraday` → `feature_intraday_pkey`
- `trading_os_pro.instrument_master` → `instrument_master_pkey`
- `trading_os_pro.ml_features` → `idx_ml_features_label`
- `trading_os_pro.ml_features` → `idx_ml_features_r_multiple`
- `trading_os_pro.ml_features` → `idx_ml_features_symbol_ts`
- `trading_os_pro.ml_features` → `ml_features_pkey`
- `trading_os_pro.ohlc_1m` → `idx_trading_os_pro_ohlc_1m_ts`
- `trading_os_pro.ohlc_1m` → `ohlc_1m_pkey`
- `trading_os_pro.ohlc_1m_replay` → `ohlc_1m_replay_pkey`
- `trading_os_pro.orderbook_depth_30` → `idx_orderbook_depth_30_ts`
- `trading_os_pro.orderbook_depth_30` → `orderbook_depth_30_pkey`
- `trading_os_pro.orderflow_1m` → `orderflow_1m_pkey`
- `trading_os_pro.orderflow_fusion_signals` → `orderflow_fusion_signals_pkey`
- `trading_os_pro.orderflow_signals` → `orderflow_signals_pkey`
- `trading_os_pro.orderflow_signals_depth30` → `orderflow_signals_depth30_pkey`
- `trading_os_pro.orders` → `orders_pkey`
- `trading_os_pro.positions` → `positions_pkey`
- `trading_os_pro.risk_state` → `risk_state_pkey`
- `trading_os_pro.signal_scores` → `signal_scores_pkey`
- `trading_os_pro.signals` → `signals_pkey`
- `trading_os_pro.spoof_signals_depth30` → `spoof_signals_depth30_pkey`
- `trading_os_pro.stacked_liquidity_signals_depth30` → `stacked_liquidity_signals_depth30_pkey`
- `trading_os_pro.strategy_config` → `strategy_config_pkey`
- `trading_os_pro.trade_cooldown` → `trade_cooldown_pkey`
- `trading_os_pro.trade_exits` → `trade_exits_pkey`
- `trading_os_pro.trade_signals` → `idx_trade_signals_key_ts`
- `trading_os_pro.trade_signals` → `idx_trade_signals_ts`
- `trading_os_pro.trade_signals` → `trade_signals_pkey`
- `trading_os_pro.trailing_state` → `trailing_state_pkey`
- `trading_os_pro.upstox_ltpc_state` → `idx_upstox_ltpc_state_updated_at`
- `trading_os_pro.upstox_ltpc_state` → `upstox_ltpc_state_pkey`