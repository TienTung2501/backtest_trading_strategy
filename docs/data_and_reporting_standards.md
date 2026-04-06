# Data and Reporting Standards (Enterprise Baseline)

## 1) Current data storage model

- Storage engine: year-partitioned Parquet under `storage/candles/<SYMBOL>/<TIMEFRAME>/<YEAR>.parquet`
- Metadata:
  - global: `storage/candles/metadata.json`
  - per symbol: `storage/candles/<SYMBOL>/metadata.json`
- Dedup behavior on store:
  - merge existing + incoming by timestamp
  - keep latest row for duplicated timestamp

## 2) Current fetch behavior

- `SyncMarketDataUseCase` now supports incremental windows:
  - If requested range is already fully covered locally and `overwrite=false`, fetch is skipped.
  - If only head/tail is missing, only missing windows are fetched.
  - If `overwrite=true`, full requested window is fetched and overwritten for affected year partitions.

## 3) Crypto policy in system

- Canonical raw feed for crypto is 1m where available.
- When requested timeframe data is missing/partial, data feed can resample from 1m and merge.
- This enables:
  - running 1d/1h/other timeframe backtests even when only 1m is stored
  - extending higher timeframe coverage from new 1m data without manual backfill

## 4) Why BTCUSD 1d can show 2014-2026

- BTC daily history starts around 2014 on common public providers.
- If historical fetch was run with wide date windows, yearly partitions persist this full span.
- This is not wrong functionally, but may be suboptimal for local storage if only short windows are needed.

## 5) Recommended enterprise standard

- Use a 3-tier policy:
  - Bronze: immutable raw provider bars (canonical 1m for crypto)
  - Silver: cleaned + deduplicated canonical dataset (still 1m-centric)
  - Gold: materialized aggregates for commonly used timeframes/ranges
- Retention policy:
  - define per-asset/per-timeframe retention windows in config
  - scheduled pruning or archival for cold years
- Fetch policy:
  - default incremental mode (already implemented)
  - optional periodic full-reconciliation job (off-hours)
- Data quality controls:
  - duplicate-index check
  - gap check by timeframe calendar
  - anomaly checks for OHLC constraints (`low <= open/close <= high`)

## 6) Reporting architecture status and direction

Current implementation already has reusable report builders:
- trade-level details
- symbol-level summary
- monthly/yearly periodic summaries

To avoid rewrites in future, keep this extension contract:
- core report schema stays stable: `run`, `summary`, `metrics`, `reports`
- add mode-specific blocks under namespaced keys:
  - `reports.single.*` for single-strategy specific views
  - `reports.portfolio.*` for allocation/attribution/risk contribution
- never break existing keys; only add backward-compatible fields
- version the report schema (e.g., `report_schema_version`)

## 7) Operational recommendation

- For daily use: fetch incrementally, run strategy/portfolio, persist summary/trades.
- For maintenance windows:
  - run data quality audits
  - prune redundant higher timeframe data covered by 1m (`python main.py --data-prune-derived-from-1m`)
  - refresh metadata
  - prune/archive outside retention policy
