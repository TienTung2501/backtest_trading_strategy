# Backtest Investment Memo

## 1) Run Profile

- Mode: single
- Strategy: trend_following
- Symbol: TLT
- Timeframe: 1d
- Period: 2002-07-30T00:00:00 -> 2026-04-02T00:00:00
- Execution mode: next_bar_open
- Report template: strategy_run_standard

## 2) KPI Snapshot

| Metric | Value |
| --- | --- |
| Final capital | $92,844.63 |
| Total return | -7.16% |
| Max drawdown | -7.70% |
| Sharpe | -0.33 |
| Sortino | -0.17 |
| Calmar | -0.04 |
| Profit factor | 0.27 |
| Win rate | 23.08% |
| Total trades | 26 |

## 3) Period Diagnostics

- Best month: 2007-11 (1.24%)
- Worst month: 2024-12 (-1.18%)
- Best year: 2007 (0.98%)
- Worst year: 2024 (-1.38%)

## 4) Execution Quality

- Median signal-to-entry delay (seconds): 86400.0
- Median signal-to-exit delay (seconds): 0.0
- Average entry slippage cost: 0.22%
- Average exit slippage cost: 0.00%

## 5) Institutional Risk Notes

- Risk-adjusted return is modest (Sharpe < 0.75).

## 6) Suggested Next Checks

- Validate robustness with rolling out-of-sample or walk-forward windows.
- Compare against benchmark and passive baseline over the same period.
- Run sensitivity tests on core parameters and execution assumptions.
