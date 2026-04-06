# Backtest Investment Memo

## 1) Run Profile

- Mode: single
- Strategy: trend_following
- Symbol: GLD
- Timeframe: 1d
- Period: 2004-11-18T00:00:00 -> 2026-03-16T00:00:00
- Execution mode: next_bar_open
- Report template: strategy_run_standard

## 2) KPI Snapshot

| Metric | Value |
| --- | --- |
| Final capital | $110,209.09 |
| Total return | 10.21% |
| Max drawdown | -3.18% |
| Sharpe | 0.32 |
| Sortino | 0.21 |
| Calmar | 0.15 |
| Profit factor | 2.59 |
| Win rate | 52.94% |
| Total trades | 34 |

## 3) Period Diagnostics

- Best month: 2026-02 (1.79%)
- Worst month: 2023-02 (-1.20%)
- Best year: 2025 (2.96%)
- Worst year: 2024 (-0.73%)

## 4) Execution Quality

- Median signal-to-entry delay (seconds): 86400.0
- Median signal-to-exit delay (seconds): 0.0
- Average entry slippage cost: 0.13%
- Average exit slippage cost: 0.18%

## 5) Institutional Risk Notes

- Risk-adjusted return is modest (Sharpe < 0.75).

## 6) Suggested Next Checks

- Validate robustness with rolling out-of-sample or walk-forward windows.
- Compare against benchmark and passive baseline over the same period.
- Run sensitivity tests on core parameters and execution assumptions.
