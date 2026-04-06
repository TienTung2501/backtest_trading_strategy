# Backtest Investment Memo

## 1) Run Profile

- Mode: single
- Strategy: trend_following
- Symbol: VIX_X
- Timeframe: 1d
- Period: 1990-01-02T00:00:00 -> 2026-04-02T00:00:00
- Execution mode: next_bar_open
- Report template: strategy_run_standard

## 2) KPI Snapshot

| Metric | Value |
| --- | --- |
| Final capital | $84,546.75 |
| Total return | -15.45% |
| Max drawdown | -16.35% |
| Sharpe | -0.15 |
| Sortino | -0.09 |
| Calmar | -0.03 |
| Profit factor | 0.33 |
| Win rate | 17.78% |
| Total trades | 45 |

## 3) Period Diagnostics

- Best month: 2020-02 (4.22%)
- Worst month: 2020-04 (-3.52%)
- Best year: 2020 (3.88%)
- Worst year: 2021 (-4.25%)

## 4) Execution Quality

- Median signal-to-entry delay (seconds): 86400.0
- Median signal-to-exit delay (seconds): 0.0
- Average entry slippage cost: -1.12%
- Average exit slippage cost: 0.23%

## 5) Institutional Risk Notes

- Risk-adjusted return is modest (Sharpe < 0.75).

## 6) Suggested Next Checks

- Validate robustness with rolling out-of-sample or walk-forward windows.
- Compare against benchmark and passive baseline over the same period.
- Run sensitivity tests on core parameters and execution assumptions.
