# Data Duplicate Audit Report (2026-04-04)

## Scope

- Full storage scan under `storage/candles`
- All symbols and timeframes
- Checks:
  - duplicates inside each parquet file
  - duplicates across yearly parquet files in same symbol/timeframe group

## Result summary

- audited groups: 14
- duplicate groups: 0
- cleanup action required: none

## Group snapshot

- ADAUSD 1m: rows 4,157,108, duplicates 0
- BNBUSD 1m: rows 4,388,079, duplicates 0
- BTCUSD 1d: rows 4,198, duplicates 0
- BTCUSD 1m: rows 4,504,293, duplicates 0
- CL_F 1d: rows 6,417, duplicates 0
- DOGEUSD 1m: rows 3,520,083, duplicates 0
- ETHUSD 1m: rows 4,504,293, duplicates 0
- EURUSD_X 1d: rows 5,782, duplicates 0
- GC_F 1d: rows 6,408, duplicates 0
- GLD 1d: rows 5,363, duplicates 0
- QQQ 1d: rows 6,796, duplicates 0
- SPY 1d: rows 8,338, duplicates 0
- TNX 1d: rows 9,086, duplicates 0
- USO 1d: rows 5,014, duplicates 0

## Interpretation

The long history range (for example BTCUSD 1d from 2014 to 2026) is coverage depth, not duplication.

## Operational command set

- audit: `python main.py --data-audit`
- cleanup (if duplicates exist): `python main.py --data-clean-duplicates`
