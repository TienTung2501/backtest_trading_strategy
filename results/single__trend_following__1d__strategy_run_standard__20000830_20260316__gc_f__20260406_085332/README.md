# Backtest Investment Memo

## 1) Run Profile

- Mode: single
- Strategy: trend_following
- Symbol: GC_F
- Timeframe: 1d
- Period: 2000-08-30T00:00:00 -> 2026-03-16T00:00:00
- Execution mode: next_bar_open
- Report template: strategy_run_standard

## 2) KPI Snapshot

| Metric | Value |
| --- | --- |
| Final capital | $109,780.77 |
| Total return | 9.78% |
| Max drawdown | -3.95% |
| Sharpe | 0.25 |
| Sortino | 0.17 |
| Calmar | 0.10 |
| Profit factor | 1.92 |
| Win rate | 47.92% |
| Total trades | 48 |

## 3) Period Diagnostics

- Best month: 2026-02 (1.86%)
- Worst month: 2002-06 (-1.10%)
- Best year: 2025 (3.92%)
- Worst year: 2004 (-1.59%)

## 4) Execution Quality

- Median signal-to-entry delay (seconds): 86400.0
- Median signal-to-exit delay (seconds): 0.0
- Average entry slippage cost: 0.24%
- Average exit slippage cost: 0.13%

## 5) Institutional Risk Notes

- Risk-adjusted return is modest (Sharpe < 0.75).

## 6) Suggested Next Checks

- Validate robustness with rolling out-of-sample or walk-forward windows.
- Compare against benchmark and passive baseline over the same period.
- Run sensitivity tests on core parameters and execution assumptions.
