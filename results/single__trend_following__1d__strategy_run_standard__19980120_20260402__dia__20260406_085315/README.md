# Backtest Investment Memo

## 1) Run Profile

- Mode: single
- Strategy: trend_following
- Symbol: DIA
- Timeframe: 1d
- Period: 1998-01-20T00:00:00 -> 2026-04-02T00:00:00
- Execution mode: next_bar_open
- Report template: strategy_run_standard

## 2) KPI Snapshot

| Metric | Value |
| --- | --- |
| Final capital | $102,335.27 |
| Total return | 2.34% |
| Max drawdown | -6.40% |
| Sharpe | 0.09 |
| Sortino | 0.05 |
| Calmar | 0.01 |
| Profit factor | 1.26 |
| Win rate | 40.00% |
| Total trades | 45 |

## 3) Period Diagnostics

- Best month: 2018-01 (1.67%)
- Worst month: 2018-02 (-1.52%)
- Best year: 2017 (3.12%)
- Worst year: 2000 (-1.94%)

## 4) Execution Quality

- Median signal-to-entry delay (seconds): 86400.0
- Median signal-to-exit delay (seconds): 0.0
- Average entry slippage cost: -0.04%
- Average exit slippage cost: 0.08%

## 5) Institutional Risk Notes

- Risk-adjusted return is modest (Sharpe < 0.75).

## 6) Suggested Next Checks

- Validate robustness with rolling out-of-sample or walk-forward windows.
- Compare against benchmark and passive baseline over the same period.
- Run sensitivity tests on core parameters and execution assumptions.
