# Backtest Investment Memo

## 1) Run Profile

- Mode: single
- Strategy: trend_following
- Symbol: SP500_X
- Timeframe: 1d
- Period: 1976-01-02T00:00:00 -> 2026-04-02T00:00:00
- Execution mode: next_bar_open
- Report template: strategy_run_standard

## 2) KPI Snapshot

| Metric | Value |
| --- | --- |
| Final capital | $118,294.49 |
| Total return | 18.29% |
| Max drawdown | -3.71% |
| Sharpe | 0.31 |
| Sortino | 0.21 |
| Calmar | 0.09 |
| Profit factor | 2.15 |
| Win rate | 44.30% |
| Total trades | 79 |

## 3) Period Diagnostics

- Best month: 1985-05 (2.56%)
- Worst month: 1990-01 (-1.54%)
- Best year: 1985 (4.30%)
- Worst year: 1990 (-1.69%)

## 4) Execution Quality

- Median signal-to-entry delay (seconds): 86400.0
- Median signal-to-exit delay (seconds): 0.0
- Average entry slippage cost: 0.07%
- Average exit slippage cost: 0.03%

## 5) Institutional Risk Notes

- Risk-adjusted return is modest (Sharpe < 0.75).

## 6) Suggested Next Checks

- Validate robustness with rolling out-of-sample or walk-forward windows.
- Compare against benchmark and passive baseline over the same period.
- Run sensitivity tests on core parameters and execution assumptions.
