# Backtest Investment Memo

## 1) Run Profile

- Mode: single
- Strategy: trend_following
- Symbol: TNX
- Timeframe: 1d
- Period: 1990-01-02T00:00:00 -> 2026-03-16T00:00:00
- Execution mode: next_bar_open
- Report template: strategy_run_standard

## 2) KPI Snapshot

| Metric | Value |
| --- | --- |
| Final capital | $105,592.07 |
| Total return | 5.59% |
| Max drawdown | -4.26% |
| Sharpe | 0.17 |
| Sortino | 0.11 |
| Calmar | 0.04 |
| Profit factor | 1.66 |
| Win rate | 44.19% |
| Total trades | 43 |

## 3) Period Diagnostics

- Best month: 2016-11 (2.13%)
- Worst month: 2001-07 (-0.86%)
- Best year: 2013 (3.53%)
- Worst year: 1999 (-1.56%)

## 4) Execution Quality

- Median signal-to-entry delay (seconds): 86400.0
- Median signal-to-exit delay (seconds): 0.0
- Average entry slippage cost: 0.36%
- Average exit slippage cost: 0.07%

## 5) Institutional Risk Notes

- Risk-adjusted return is modest (Sharpe < 0.75).

## 6) Suggested Next Checks

- Validate robustness with rolling out-of-sample or walk-forward windows.
- Compare against benchmark and passive baseline over the same period.
- Run sensitivity tests on core parameters and execution assumptions.
