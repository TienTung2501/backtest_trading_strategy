# Backtest Investment Memo

## 1) Run Profile

- Mode: single
- Strategy: trend_following
- Symbol: IWM
- Timeframe: 1d
- Period: 2000-05-26T00:00:00 -> 2026-04-02T00:00:00
- Execution mode: next_bar_open
- Report template: strategy_run_standard

## 2) KPI Snapshot

| Metric | Value |
| --- | --- |
| Final capital | $99,378.02 |
| Total return | -0.62% |
| Max drawdown | -5.78% |
| Sharpe | -0.02 |
| Sortino | -0.01 |
| Calmar | -0.00 |
| Profit factor | 0.97 |
| Win rate | 48.48% |
| Total trades | 33 |

## 3) Period Diagnostics

- Best month: 2003-05 (1.44%)
- Worst month: 2010-06 (-0.95%)
- Best year: 2003 (1.66%)
- Worst year: 2024 (-1.70%)

## 4) Execution Quality

- Median signal-to-entry delay (seconds): 86400.0
- Median signal-to-exit delay (seconds): 0.0
- Average entry slippage cost: -0.10%
- Average exit slippage cost: 0.15%

## 5) Institutional Risk Notes

- Risk-adjusted return is modest (Sharpe < 0.75).

## 6) Suggested Next Checks

- Validate robustness with rolling out-of-sample or walk-forward windows.
- Compare against benchmark and passive baseline over the same period.
- Run sensitivity tests on core parameters and execution assumptions.
