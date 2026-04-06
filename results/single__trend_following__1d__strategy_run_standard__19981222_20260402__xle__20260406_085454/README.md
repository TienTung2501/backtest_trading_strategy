# Backtest Investment Memo

## 1) Run Profile

- Mode: single
- Strategy: trend_following
- Symbol: XLE
- Timeframe: 1d
- Period: 1998-12-22T00:00:00 -> 2026-04-02T00:00:00
- Execution mode: next_bar_open
- Report template: strategy_run_standard

## 2) KPI Snapshot

| Metric | Value |
| --- | --- |
| Final capital | $100,290.90 |
| Total return | 0.29% |
| Max drawdown | -3.92% |
| Sharpe | 0.02 |
| Sortino | 0.01 |
| Calmar | 0.00 |
| Profit factor | 1.07 |
| Win rate | 32.50% |
| Total trades | 40 |

## 3) Period Diagnostics

- Best month: 2026-02 (1.26%)
- Worst month: 1999-11 (-0.99%)
- Best year: 2014 (2.38%)
- Worst year: 2013 (-2.03%)

## 4) Execution Quality

- Median signal-to-entry delay (seconds): 86400.0
- Median signal-to-exit delay (seconds): 0.0
- Average entry slippage cost: 0.23%
- Average exit slippage cost: 0.01%

## 5) Institutional Risk Notes

- Risk-adjusted return is modest (Sharpe < 0.75).

## 6) Suggested Next Checks

- Validate robustness with rolling out-of-sample or walk-forward windows.
- Compare against benchmark and passive baseline over the same period.
- Run sensitivity tests on core parameters and execution assumptions.
