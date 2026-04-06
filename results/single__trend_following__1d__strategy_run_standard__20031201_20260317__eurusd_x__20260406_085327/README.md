# Backtest Investment Memo

## 1) Run Profile

- Mode: single
- Strategy: trend_following
- Symbol: EURUSD_X
- Timeframe: 1d
- Period: 2003-12-01T00:00:00 -> 2026-03-17T00:00:00
- Execution mode: next_bar_open
- Report template: strategy_run_standard

## 2) KPI Snapshot

| Metric | Value |
| --- | --- |
| Final capital | $95,702.14 |
| Total return | -4.30% |
| Max drawdown | -7.74% |
| Sharpe | -0.17 |
| Sortino | -0.10 |
| Calmar | -0.03 |
| Profit factor | 0.68 |
| Win rate | 32.35% |
| Total trades | 34 |

## 3) Period Diagnostics

- Best month: 2020-07 (1.14%)
- Worst month: 2020-03 (-1.07%)
- Best year: 2017 (1.94%)
- Worst year: 2008 (-2.30%)

## 4) Execution Quality

- Median signal-to-entry delay (seconds): 86400.0
- Median signal-to-exit delay (seconds): 0.0
- Average entry slippage cost: 0.33%
- Average exit slippage cost: 0.09%

## 5) Institutional Risk Notes

- Risk-adjusted return is modest (Sharpe < 0.75).

## 6) Suggested Next Checks

- Validate robustness with rolling out-of-sample or walk-forward windows.
- Compare against benchmark and passive baseline over the same period.
- Run sensitivity tests on core parameters and execution assumptions.
