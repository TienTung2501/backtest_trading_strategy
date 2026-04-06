# Backtest Investment Memo

## 1) Run Profile

- Mode: single
- Strategy: trend_following
- Symbol: BTCUSD
- Timeframe: 1d
- Period: 2015-01-01T00:00:00 -> 2021-01-01T00:00:00
- Execution mode: next_bar_open
- Report template: strategy_run_standard

## 2) KPI Snapshot

| Metric | Value |
| --- | --- |
| Final capital | $147,244.36 |
| Total return | 47.24% |
| Max drawdown | -8.99% |
| Sharpe | 1.09 |
| Sortino | 0.82 |
| Calmar | 0.56 |
| Profit factor | 38.80 |
| Win rate | 71.43% |
| Total trades | 14 |

## 3) Period Diagnostics

- Best month: 2020-12 (6.27%)
- Worst month: 2017-01 (-5.05%)
- Best year: 2020 (11.68%)
- Worst year: 2018 (-1.75%)

## 4) Execution Quality

- Median signal-to-entry delay (seconds): 86400.0
- Median signal-to-exit delay (seconds): 0.0
- Average entry slippage cost: 0.09%
- Average exit slippage cost: 0.08%

## 5) Institutional Risk Notes

- Sample size is small (<20 closed trades); stability of statistics is limited.
- High profit factor with low trade count may indicate concentration risk.

## 6) Suggested Next Checks

- Validate robustness with rolling out-of-sample or walk-forward windows.
- Compare against benchmark and passive baseline over the same period.
- Run sensitivity tests on core parameters and execution assumptions.
