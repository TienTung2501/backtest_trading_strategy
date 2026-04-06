# Clean Architecture Blueprint

## Dependency direction

Allowed direction:

interfaces -> application -> domain
infrastructure -> application -> domain

Forbidden direction:

- domain importing infrastructure/interfaces
- application importing interfaces

## Layer responsibilities

### Domain
- Core business entities
- Trading invariants and trading rules
- Backtest engine and metrics logic
- No I/O concerns

### Application
- Use-case orchestration
- Coordinates entities + domain services
- Depends on abstraction ports for external systems

### Infrastructure
- Implements ports from application
- File/database/exchange adapters
- Strategy factory/registry adapters

### Interfaces
- CLI/API controllers
- Input parsing and output formatting
- Calls application use-cases only

## Current concrete mapping

- Domain entities: `quantsystem/domain/entities/*`
- Domain services: `quantsystem/domain/services/*`
- Application use-cases:
	- `quantsystem/application/use_cases/run_backtest.py`
	- `quantsystem/application/use_cases/run_portfolio_backtest.py`
	- `quantsystem/application/use_cases/sync_market_data.py`
- Data adapter: `quantsystem/infrastructure/market_data/parquet_feed.py`
- External fetch adapter: `quantsystem/infrastructure/market_data/yfinance_fetcher.py`
- Strategy adapter: `quantsystem/infrastructure/strategy/registry_adapter.py`
- CLI adapter: `quantsystem/interfaces/cli/backtest_cli.py`

## Migration status

- Old compatibility facade packages were removed after import migration.
- Source of truth is now fully in the clean layers listed above.
