# QuantSystem - Clean Architecture Trading System

This codebase is organized as a layered clean architecture for trading/backtest workflows.

## How to run

1. Update [run.yaml](run.yaml)
2. Execute:

```bash
python main.py --config run.yaml
```

No per-strategy runner file is required.

Supported runtime modes:
- `single`: one strategy on one symbol
- `portfolio`: weighted multi-asset, multi-strategy run
- `paper`: historical paper-trading replay with execution receipts
- `live`: one live decision cycle (safe dry-run execution by default)

## CLI examples

```bash
python main.py --list-strategies
python main.py --config run.yaml --strategy trend_following_v0 --symbol SPY --timeframe 1d
python main.py --config run.yaml --set-param atr_period=20 --set-param atr_multiplier=2.5
python main.py --config quantsystem/config/config.yaml --mode portfolio
python main.py --config run.yaml --mode paper --strategy trend_rider --symbol BTCUSD --timeframe 1d
python main.py --config run.yaml --mode live --strategy trend_rider --symbol BTCUSD --timeframe 1d --live-lookback 800
python main.py --data-status
python main.py --data-audit
python main.py --data-clean-duplicates
python main.py --data-prune-derived-from-1m
python main.py --fetch-yf --symbol BTCUSD --source-symbol BTC-USD --timeframe 1d --start 2024-01-01 --end 2024-12-31
```

## Layered architecture

### Domain (core business rules)
- Path: `quantsystem/domain`
- Contains:
	- `entities`: `Signal`, `Position`, `TradeRecord`, `Timeframe`, `Order`
	- `services`: `BacktestEngine`, `BacktestResult`, `compute_metrics`, `monte_carlo_simulation`
- Rule: domain does not depend on infrastructure or interfaces.

### Application (use cases)
- Path: `quantsystem/application`
- Contains:
	- `ports`: abstract contracts (e.g. `MarketDataPort`)
	- `use_cases`: orchestration (`RunBacktestUseCase`, `RunPortfolioBacktestUseCase`, `RunPaperTradingUseCase`, `RunLiveTradingUseCase`, `SyncMarketDataUseCase`)
- Rule: application depends on domain + ports only.

### Infrastructure (adapters)
- Path: `quantsystem/infrastructure`
- Contains:
	- Market data adapter (`ParquetStore`, `HistoricalDataFeed`, `YFinanceFetcher`)
	- Strategy registry adapter (`StrategyRegistryAdapter`)
	- Execution adapters (`PaperExecutionAdapter`, `DryRunLiveExecutionAdapter`)
- Rule: infrastructure implements application ports.

### Interfaces (delivery)
- Path: `quantsystem/interfaces`
- Contains CLI adapter (`run_cli`) for single/portfolio/paper/live execution, fetch, status, and output persistence.

### Legacy cleanup
- Deprecated compatibility folders were removed.
- Canonical paths are now only: `domain`, `application`, `infrastructure`, `interfaces`, `strategy`, `config`.

## Output artifacts

Each run writes to `results/`:
- `*_summary.json`
- `*_trades.csv` (single/portfolio/paper)
- `live_orders.jsonl` (live dry-run execution log)

`*_summary.json` includes:
- run metadata (mode, symbol(s), strategy, period, params)
- summary + metrics
- `reports.trade_details` (SL/TP/RR/MAE/MFE/exit reason)
- `reports.symbol_summary`
- `reports.monthly`
- `reports.yearly`

## Enterprise standards

- Data/reporting baseline and scaling policy: [docs/data_and_reporting_standards.md](docs/data_and_reporting_standards.md)
- Backtest reporting and portfolio assessment: [docs/backtest_reporting_and_portfolio_report_20260404.md](docs/backtest_reporting_and_portfolio_report_20260404.md)
- Data duplicate audit snapshot: [docs/data_duplicate_audit_20260404.md](docs/data_duplicate_audit_20260404.md)
- Live/paper trading roadmap: [docs/live_paper_trading_roadmap_20260404.md](docs/live_paper_trading_roadmap_20260404.md)

## Class placement guideline

- New entity/value object: add under `quantsystem/domain/entities`
- New business rule/algorithm: add under `quantsystem/domain/services`
- New use case: add under `quantsystem/application/use_cases`
- New external integration (exchange, db, queue): add under `quantsystem/infrastructure`
- New API/CLI/UI transport logic: add under `quantsystem/interfaces`
