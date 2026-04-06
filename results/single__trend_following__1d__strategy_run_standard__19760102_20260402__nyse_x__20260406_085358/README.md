# Backtest Investment Memo

## 1) Run Profile

- Mode: single
- Strategy: trend_following
- Symbol: NYSE_X
- Timeframe: 1d
- Period: 1976-01-02T00:00:00 -> 2026-04-02T00:00:00
- Execution mode: next_bar_open
- Report template: strategy_run_standard

## 2) KPI Snapshot

| Metric | Value |
| --- | --- |
| Final capital | $113,171.63 |
| Total return | 13.17% |
| Max drawdown | -3.72% |
| Sharpe | 0.24 |
| Sortino | 0.16 |
| Calmar | 0.07 |
| Profit factor | 1.77 |
| Win rate | 45.45% |
| Total trades | 77 |

## 3) Period Diagnostics

- Best month: 2003-12 (1.46%)
- Worst month: 1989-10 (-1.16%)
- Best year: 1995 (5.58%)
- Worst year: 2007 (-1.96%)

## 4) Execution Quality

- Median signal-to-entry delay (seconds): 86400.0
- Median signal-to-exit delay (seconds): 0.0
- Average entry slippage cost: 0.13%
- Average exit slippage cost: 0.39%

## 5) Institutional Risk Notes

- Risk-adjusted return is modest (Sharpe < 0.75).

## 6) Suggested Next Checks

- Validate robustness with rolling out-of-sample or walk-forward windows.
- Compare against benchmark and passive baseline over the same period.
- Run sensitivity tests on core parameters and execution assumptions.
