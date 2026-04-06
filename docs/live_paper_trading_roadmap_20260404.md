# Live and Paper Trading Roadmap (2026-04-04)

## 1) Goal

Extend the same strategy and reporting core from backtest into:
- paper trading (simulated execution on live market feed)
- live trading (real broker/exchange execution)

without rewriting strategy logic.

## 2) Current foundation

Already available:
- strategy registry and config-driven execution
- domain entities for signal/order/position/trade
- risk and metric logic reusable from backtest core
- mode enum in settings (`backtest`, `paper`, `live`)

Not yet implemented end-to-end:
- execution adapters (paper/live broker gateways)
- event loop scheduler for bar/tick processing in real time
- order state lifecycle persistence and reconciliation

## 3) Target architecture

Add these interfaces (application ports):
- MarketDataStreamPort
  - subscribe(symbol, timeframe)
  - on_bar(callback)
- ExecutionPort
  - submit_order(order)
  - cancel_order(order_id)
  - get_order_status(order_id)
- PortfolioStateStorePort
  - save/load positions, orders, fills, balances
- ClockPort
  - market time source (real and simulated)

Adapters (infrastructure):
- PaperExecutionAdapter
- ExchangeExecutionAdapter (Binance, broker APIs, etc.)
- Redis/Postgres state store adapter
- WebSocket market feed adapter

## 4) Runtime mode model

Recommended CLI mode extension:
- `--mode single|portfolio|paper|live`

Config sections:
- `paper:`
  - feed source
  - fill model (slippage/latency/partial fill)
  - replay or live stream
- `live:`
  - broker account mapping
  - order routing policy
  - kill-switch and guardrails

## 5) Reporting for paper/live

Reuse existing summary schema and add mode-specific blocks:
- `reports.execution_quality`
  - slippage realized, fill latency, rejection rate
- `reports.risk_monitoring`
  - intraday drawdown, exposure by symbol/strategy, limits breached
- `reports.operations`
  - reconnect count, stale feed windows, heartbeat status

Keep `report_schema_version` and evolve by additive fields only.

## 6) Rollout phases

Phase 1: Paper MVP
- real-time bar ingestion
- simulated order/fill engine
- persistent state snapshots
- same summary/trade reports as backtest plus execution_quality

Phase 2: Live shadow mode
- run live feed + paper execution in parallel
- compare paper fills vs market prints
- validate risk controls and operational alerts

Phase 3: Controlled live
- small capital limits
- kill-switch + circuit breakers
- full audit trail and reconciliation jobs

Phase 4: Production hardening
- HA deployment pattern
- monitoring dashboards and on-call runbooks
- compliance logging and retention policy

## 7) Minimum controls required before live

- hard max position/notional caps
- daily loss and drawdown circuit breakers
- stale data protection
- duplicate order prevention
- idempotent order submission and reconciliation
- emergency flatten and disable switch

## 8) Suggested next implementation order

1. Define new ports for streaming/execution/state.
2. Build PaperExecutionAdapter first.
3. Add paper mode CLI and config wiring.
4. Add execution/risk operational report sections.
5. Add live adapter behind feature flags.
