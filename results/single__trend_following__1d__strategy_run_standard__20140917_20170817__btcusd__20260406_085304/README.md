# Backtest Investment Memo

## 1) Run Profile

- Mode: single
- Strategy: trend_following
- Symbol: BTCUSD
- Timeframe: 1d
- Period: 2014-09-17T00:00:00 -> 2017-08-17T00:00:00
- Execution mode: next_bar_open
- Report template: strategy_run_standard

## 2) KPI Snapshot

| Metric | Value |
| --- | --- |
| Final capital | $123,766.23 |
| Total return | 23.77% |
| Max drawdown | -8.99% |
| Sharpe | 1.09 |
| Sortino | 0.88 |
| Calmar | 0.71 |
| Profit factor | inf |
| Win rate | 100.00% |
| Total trades | 8 |

## 3) Period Diagnostics

- Best month: 2016-12 (5.56%)
- Worst month: 2017-01 (-5.05%)
- Best year: 2016 (10.07%)
- Worst year: 2017 (1.71%)

## 4) Execution Quality

- Median signal-to-entry delay (seconds): 86400.0
- Median signal-to-exit delay (seconds): 0.0
- Average entry slippage cost: 0.12%
- Average exit slippage cost: 0.09%

## 5) Institutional Risk Notes

- Sample size is small (<20 closed trades); stability of statistics is limited.
- High profit factor with low trade count may indicate concentration risk.

## 6) Suggested Next Checks

- Validate robustness with rolling out-of-sample or walk-forward windows.
- Compare against benchmark and passive baseline over the same period.
- Run sensitivity tests on core parameters and execution assumptions.
