# Backtest Investment Memo

## 1) Run Profile

- Mode: single
- Strategy: trend_following
- Symbol: SPY
- Timeframe: 1d
- Period: 1993-01-29T00:00:00 -> 2026-03-16T00:00:00
- Execution mode: next_bar_open
- Report template: strategy_run_standard

## 2) KPI Snapshot

| Metric | Value |
| --- | --- |
| Final capital | $114,360.82 |
| Total return | 14.36% |
| Max drawdown | -3.86% |
| Sharpe | 0.39 |
| Sortino | 0.25 |
| Calmar | 0.11 |
| Profit factor | 2.42 |
| Win rate | 49.02% |
| Total trades | 51 |

## 3) Period Diagnostics

- Best month: 2018-01 (1.80%)
- Worst month: 2018-02 (-1.54%)
- Best year: 1995 (3.93%)
- Worst year: 2010 (-1.00%)

## 4) Execution Quality

- Median signal-to-entry delay (seconds): 86400.0
- Median signal-to-exit delay (seconds): 0.0
- Average entry slippage cost: 0.11%
- Average exit slippage cost: 0.07%

## 5) Institutional Risk Notes

- Risk-adjusted return is modest (Sharpe < 0.75).

## 6) Suggested Next Checks

- Validate robustness with rolling out-of-sample or walk-forward windows.
- Compare against benchmark and passive baseline over the same period.
- Run sensitivity tests on core parameters and execution assumptions.
