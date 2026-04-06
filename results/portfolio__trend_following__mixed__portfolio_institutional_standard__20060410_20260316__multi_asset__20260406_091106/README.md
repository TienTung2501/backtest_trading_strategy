# Backtest Investment Memo

## 1) Run Profile

- Mode: portfolio
- Strategy: trend_following
- Symbol: MULTI_ASSET
- Timeframe: mixed
- Period: 2006-04-10T00:00:00 -> 2026-03-16T00:00:00
- Execution mode: next_bar_open
- Report template: portfolio_institutional_standard

## 2) KPI Snapshot

| Metric | Value |
| --- | --- |
| Final capital | $106,735.45 |
| Total return | 6.74% |
| Max drawdown | -1.24% |
| Sharpe | 0.83 |
| Sortino | 0.55 |
| Calmar | 0.80 |
| Profit factor | 2.06 |
| Win rate | 45.93% |
| Total trades | 172 |

## 3) Period Diagnostics

- Best month: 2009-11 (0.75%)
- Worst month: 2018-02 (-0.49%)
- Best year: 2025 (1.53%)
- Worst year: 2014 (-0.63%)

## 4) Execution Quality

- Median signal-to-entry delay (seconds): 86400.0
- Median signal-to-exit delay (seconds): 0.0
- Average entry slippage cost: 0.23%
- Average exit slippage cost: 0.11%

## 5) Institutional Risk Notes

- No immediate critical red flags from top-line metrics; validate with out-of-sample tests.

## 6) Suggested Next Checks

- Validate robustness with rolling out-of-sample or walk-forward windows.
- Compare against benchmark and passive baseline over the same period.
- Run sensitivity tests on core parameters and execution assumptions.
