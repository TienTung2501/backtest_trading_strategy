# Backtest Investment Memo

## 1) Run Profile

- Mode: single
- Strategy: trend_following
- Symbol: XLK
- Timeframe: 1d
- Period: 1998-12-22T00:00:00 -> 2026-04-02T00:00:00
- Execution mode: next_bar_open
- Report template: strategy_run_standard

## 2) KPI Snapshot

| Metric | Value |
| --- | --- |
| Final capital | $101,958.01 |
| Total return | 1.96% |
| Max drawdown | -4.99% |
| Sharpe | 0.07 |
| Sortino | 0.05 |
| Calmar | 0.01 |
| Profit factor | 1.21 |
| Win rate | 48.00% |
| Total trades | 50 |

## 3) Period Diagnostics

- Best month: 2025-09 (1.47%)
- Worst month: 2025-11 (-1.38%)
- Best year: 2025 (2.74%)
- Worst year: 2022 (-1.72%)

## 4) Execution Quality

- Median signal-to-entry delay (seconds): 86400.0
- Median signal-to-exit delay (seconds): 0.0
- Average entry slippage cost: 0.09%
- Average exit slippage cost: 0.12%

## 5) Institutional Risk Notes

- Risk-adjusted return is modest (Sharpe < 0.75).

## 6) Suggested Next Checks

- Validate robustness with rolling out-of-sample or walk-forward windows.
- Compare against benchmark and passive baseline over the same period.
- Run sensitivity tests on core parameters and execution assumptions.
