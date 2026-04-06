# Backtest Investment Memo

## 1) Run Profile

- Mode: single
- Strategy: trend_following
- Symbol: USO
- Timeframe: 1d
- Period: 2006-04-10T00:00:00 -> 2026-03-16T00:00:00
- Execution mode: next_bar_open
- Report template: strategy_run_standard

## 2) KPI Snapshot

| Metric | Value |
| --- | --- |
| Final capital | $105,193.19 |
| Total return | 5.19% |
| Max drawdown | -4.91% |
| Sharpe | 0.22 |
| Sortino | 0.13 |
| Calmar | 0.05 |
| Profit factor | 1.64 |
| Win rate | 36.00% |
| Total trades | 25 |

## 3) Period Diagnostics

- Best month: 2026-03 (3.92%)
- Worst month: 2008-01 (-1.14%)
- Best year: 2026 (4.65%)
- Worst year: 2013 (-1.24%)

## 4) Execution Quality

- Median signal-to-entry delay (seconds): 86400.0
- Median signal-to-exit delay (seconds): 0.0
- Average entry slippage cost: 0.22%
- Average exit slippage cost: 0.27%

## 5) Institutional Risk Notes

- Risk-adjusted return is modest (Sharpe < 0.75).

## 6) Suggested Next Checks

- Validate robustness with rolling out-of-sample or walk-forward windows.
- Compare against benchmark and passive baseline over the same period.
- Run sensitivity tests on core parameters and execution assumptions.
