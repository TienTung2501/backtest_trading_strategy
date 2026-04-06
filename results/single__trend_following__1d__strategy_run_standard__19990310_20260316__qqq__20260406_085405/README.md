# Backtest Investment Memo

## 1) Run Profile

- Mode: single
- Strategy: trend_following
- Symbol: QQQ
- Timeframe: 1d
- Period: 1999-03-10T00:00:00 -> 2026-03-16T00:00:00
- Execution mode: next_bar_open
- Report template: strategy_run_standard

## 2) KPI Snapshot

| Metric | Value |
| --- | --- |
| Final capital | $109,295.86 |
| Total return | 9.30% |
| Max drawdown | -3.27% |
| Sharpe | 0.31 |
| Sortino | 0.21 |
| Calmar | 0.10 |
| Profit factor | 2.13 |
| Win rate | 50.00% |
| Total trades | 44 |

## 3) Period Diagnostics

- Best month: 2018-01 (1.47%)
- Worst month: 2018-02 (-1.08%)
- Best year: 2023 (2.02%)
- Worst year: 2005 (-1.02%)

## 4) Execution Quality

- Median signal-to-entry delay (seconds): 86400.0
- Median signal-to-exit delay (seconds): 0.0
- Average entry slippage cost: 0.09%
- Average exit slippage cost: 0.01%

## 5) Institutional Risk Notes

- Risk-adjusted return is modest (Sharpe < 0.75).

## 6) Suggested Next Checks

- Validate robustness with rolling out-of-sample or walk-forward windows.
- Compare against benchmark and passive baseline over the same period.
- Run sensitivity tests on core parameters and execution assumptions.
