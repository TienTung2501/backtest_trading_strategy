# Backtest Investment Memo

## 1) Run Profile

- Mode: single
- Strategy: trend_following
- Symbol: CL_F
- Timeframe: 1d
- Period: 2000-08-23T00:00:00 -> 2026-03-16T00:00:00
- Execution mode: next_bar_open
- Report template: strategy_run_standard

## 2) KPI Snapshot

| Metric | Value |
| --- | --- |
| Final capital | $101,540.96 |
| Total return | 1.54% |
| Max drawdown | -11.23% |
| Sharpe | 0.05 |
| Sortino | 0.03 |
| Calmar | 0.01 |
| Profit factor | 1.12 |
| Win rate | 25.00% |
| Total trades | 44 |

## 3) Period Diagnostics

- Best month: 2026-03 (3.50%)
- Worst month: 2008-07 (-1.24%)
- Best year: 2008 (4.93%)
- Worst year: 2014 (-1.80%)

## 4) Execution Quality

- Median signal-to-entry delay (seconds): 86400.0
- Median signal-to-exit delay (seconds): 0.0
- Average entry slippage cost: 0.09%
- Average exit slippage cost: 0.06%

## 5) Institutional Risk Notes

- Risk-adjusted return is modest (Sharpe < 0.75).

## 6) Suggested Next Checks

- Validate robustness with rolling out-of-sample or walk-forward windows.
- Compare against benchmark and passive baseline over the same period.
- Run sensitivity tests on core parameters and execution assumptions.
