# Backtest Investment Memo

## 1) Run Profile

- Mode: single
- Strategy: trend_following
- Symbol: DOW_X
- Timeframe: 1d
- Period: 1992-01-02T00:00:00 -> 2026-04-02T00:00:00
- Execution mode: next_bar_open
- Report template: strategy_run_standard

## 2) KPI Snapshot

| Metric | Value |
| --- | --- |
| Final capital | $110,500.50 |
| Total return | 10.50% |
| Max drawdown | -6.57% |
| Sharpe | 0.26 |
| Sortino | 0.18 |
| Calmar | 0.05 |
| Profit factor | 1.70 |
| Win rate | 50.00% |
| Total trades | 60 |

## 3) Period Diagnostics

- Best month: 2017-02 (2.27%)
- Worst month: 2018-02 (-1.61%)
- Best year: 2017 (3.30%)
- Worst year: 2000 (-2.76%)

## 4) Execution Quality

- Median signal-to-entry delay (seconds): 86400.0
- Median signal-to-exit delay (seconds): 0.0
- Average entry slippage cost: 0.04%
- Average exit slippage cost: 0.05%

## 5) Institutional Risk Notes

- Risk-adjusted return is modest (Sharpe < 0.75).

## 6) Suggested Next Checks

- Validate robustness with rolling out-of-sample or walk-forward windows.
- Compare against benchmark and passive baseline over the same period.
- Run sensitivity tests on core parameters and execution assumptions.
