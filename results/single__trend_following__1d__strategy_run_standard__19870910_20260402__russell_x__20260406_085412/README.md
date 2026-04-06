# Backtest Investment Memo

## 1) Run Profile

- Mode: single
- Strategy: trend_following
- Symbol: RUSSELL_X
- Timeframe: 1d
- Period: 1987-09-10T00:00:00 -> 2026-04-02T00:00:00
- Execution mode: next_bar_open
- Report template: strategy_run_standard

## 2) KPI Snapshot

| Metric | Value |
| --- | --- |
| Final capital | $120,002.85 |
| Total return | 20.00% |
| Max drawdown | -6.11% |
| Sharpe | 0.40 |
| Sortino | 0.27 |
| Calmar | 0.08 |
| Profit factor | 2.10 |
| Win rate | 44.29% |
| Total trades | 70 |

## 3) Period Diagnostics

- Best month: 1992-01 (3.10%)
- Worst month: 2000-03 (-2.12%)
- Best year: 1995 (4.68%)
- Worst year: 2024 (-1.61%)

## 4) Execution Quality

- Median signal-to-entry delay (seconds): 86400.0
- Median signal-to-exit delay (seconds): 0.0
- Average entry slippage cost: 0.04%
- Average exit slippage cost: 0.08%

## 5) Institutional Risk Notes

- Risk-adjusted return is modest (Sharpe < 0.75).

## 6) Suggested Next Checks

- Validate robustness with rolling out-of-sample or walk-forward windows.
- Compare against benchmark and passive baseline over the same period.
- Run sensitivity tests on core parameters and execution assumptions.
