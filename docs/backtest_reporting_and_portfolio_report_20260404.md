# Backtest Reporting and Portfolio Assessment (2026-04-04)

## 1) Executive summary

This system is currently in a good state for enterprise-style backtest operations:
- single entrypoint execution
- strategy registry based onboarding
- single and portfolio run modes
- detailed report payloads with stable schema marker
- data duplicate audit/cleanup commands

Current status from runtime checks:
- single backtest run: PASS
- portfolio backtest run: PASS
- data duplicate audit: PASS, no duplicate groups

## 2) What a backtest output represents

Each run output represents the full backtest process for the selected run scope:
- scope = one strategy+symbol+timeframe (single mode)
- scope = many weighted legs (portfolio mode)

Output file is `*_summary.json` and includes:
- `run`: execution metadata and parameters
- `summary`: human-readable headline KPIs
- `metrics`: numeric KPI set for machine analysis
- `reports`: structured analytic slices
- `trades`: full trade list of the run

So the answer is: output is both full-process and periodic views.
It always contains the full trade list and full metrics, and also monthly/yearly breakdowns.

## 3) Current reporting features

Implemented report blocks:
- `reports.trade_details`
  - per-trade SL/TP, R multiple, RR net, MAE, MFE, exit reason, bars held
- `reports.symbol_summary`
  - per-symbol stats (trade count, win rate, pnl, profit factor)
- `reports.monthly`
  - monthly equity and trade metrics
- `reports.yearly`
  - yearly equity and trade metrics

Schema evolution support:
- `report_schema_version` is included in payload root.
- This allows adding new report blocks without breaking existing consumers.

## 4) Is it ready for custom reporting?

Yes, partially ready.

Why it is ready:
- report generation is centralized and composable
- output already has a stable top-level structure
- both single and portfolio reuse the same report builder path

What is still missing for full enterprise maturity:
- user-selectable report profiles (light/full/risk/attribution)
- pluggable report registry by mode and strategy family
- explicit report schema contract docs (JSON schema files)
- deterministic IDs for report sections and strong backward-compat policy

## 5) Strategy onboarding model

Current onboarding flow:
1. Add new strategy class module.
2. Register it in strategy registry (`StrategyRegistry.register(...)`).
3. Run from `main.py` via `--strategy` or config.

No extra runner file is required anymore.
This directly addresses the old pre-refactor pain point.

## 6) Portfolio capability check

Current portfolio model supports:
- many legs
- each leg can have its own strategy, symbol, timeframe, params
- weighted capital allocation across legs
- merged portfolio equity/trades/metrics output

This already supports scenarios like:
- strategy A on symbol X @ 1d
- strategy A on symbol Y @ 1h
- strategy B on symbol Z @ 1d

Current design limitation (known):
- allocation is leg-level weight based (flat list), not hierarchical strategy->assets.
- risk/cost settings are mostly global per portfolio run, not per-leg risk policy objects.

## 7) Data duplicate and range assessment

Audit result on current storage:
- duplicate groups: 0
- duplicate timestamps within file: 0
- duplicate timestamps across yearly files: 0

So BTC 1d range 2014-2026 is not duplicate evidence.
It is extended history coverage retained in storage.

## 8) Enterprise recommendations (next)

High priority:
- report profile system (`--report-profile`)
- JSON schema versioning and validation for summary files
- portfolio attribution reports (strategy contribution, symbol contribution, drawdown contribution)

Medium priority:
- retention policy engine for storage optimization (archive/prune by config)
- quality audit extensions: gap checks and OHLC sanity checks
- per-leg risk overrides for portfolio runs
