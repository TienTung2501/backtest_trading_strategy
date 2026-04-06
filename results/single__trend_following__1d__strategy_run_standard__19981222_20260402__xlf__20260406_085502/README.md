# Backtest Investment Memo

## 1) Run Profile

- Mode: single
- Strategy: trend_following
- Symbol: XLF
- Timeframe: 1d
- Period: 1998-12-22T00:00:00 -> 2026-04-02T00:00:00
- Execution mode: next_bar_open
- Report template: strategy_run_standard

## 2) KPI Snapshot

| Metric | Value |
| --- | --- |
| Final capital | $99,274.44 |
| Total return | -0.73% |
| Max drawdown | -2.78% |
| Sharpe | -0.03 |
| Sortino | -0.02 |
| Calmar | -0.01 |
| Profit factor | 0.97 |
| Win rate | 39.47% |
| Total trades | 38 |

## 3) Period Diagnostics

- Best month: 2024-11 (0.98%)
- Worst month: 2003-11 (-0.92%)
- Best year: 2021 (1.13%)
- Worst year: 2000 (-1.27%)

## 4) Execution Quality

- Median signal-to-entry delay (seconds): 86400.0
- Median signal-to-exit delay (seconds): 0.0
- Average entry slippage cost: 0.16%
- Average exit slippage cost: 0.04%

## 5) Institutional Risk Notes

- Risk-adjusted return is modest (Sharpe < 0.75).

## 6) Suggested Next Checks

- Validate robustness with rolling out-of-sample or walk-forward windows.
- Compare against benchmark and passive baseline over the same period.
- Run sensitivity tests on core parameters and execution assumptions.
