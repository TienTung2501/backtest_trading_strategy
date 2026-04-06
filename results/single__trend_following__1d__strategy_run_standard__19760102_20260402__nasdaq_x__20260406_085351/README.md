# Backtest Investment Memo

## 1) Run Profile

- Mode: single
- Strategy: trend_following
- Symbol: NASDAQ_X
- Timeframe: 1d
- Period: 1976-01-02T00:00:00 -> 2026-04-02T00:00:00
- Execution mode: next_bar_open
- Report template: strategy_run_standard

## 2) KPI Snapshot

| Metric | Value |
| --- | --- |
| Final capital | $147,215.54 |
| Total return | 47.22% |
| Max drawdown | -5.18% |
| Sharpe | 0.66 |
| Sortino | 0.46 |
| Calmar | 0.15 |
| Profit factor | 2.67 |
| Win rate | 52.13% |
| Total trades | 94 |

## 3) Period Diagnostics

- Best month: 1978-04 (2.39%)
- Worst month: 1989-10 (-1.77%)
- Best year: 1985 (5.13%)
- Worst year: 2018 (-1.47%)

## 4) Execution Quality

- Median signal-to-entry delay (seconds): 86400.0
- Median signal-to-exit delay (seconds): 0.0
- Average entry slippage cost: 0.17%
- Average exit slippage cost: 0.22%

## 5) Institutional Risk Notes

- Risk-adjusted return is modest (Sharpe < 0.75).

## 6) Suggested Next Checks

- Validate robustness with rolling out-of-sample or walk-forward windows.
- Compare against benchmark and passive baseline over the same period.
- Run sensitivity tests on core parameters and execution assumptions.
