# Handoff — Stage 01: Domain Periodic Engine, Portfolio Attribution & Config

> File gọn ≤ 150 dòng làm đầu vào tối thiểu cho phiên Stage 2.

## 1. Tóm Tắt Đã Hoàn Thành
- Nâng cấp lõi phân kỳ ở Domain (`quantsystem/domain/services/reporting.py`) hỗ trợ đầy đủ `M` (`YYYY-MM`), `Q` (`YYYY-Q1..Q4`), `Y` (`YYYY`) với chuẩn hóa UTC nhất quán cho `equity_curve`, `drawdown_curve`, `bar_rebalance_costs` và `trade.entry_time/exit_time`.
- Triển khai `normalize_period_mode()`, `build_periodic_breakdown()` (carry-over `start_equity`, anchored intra-period drawdown, global drawdown, cross-boundary trades, JSON-safe `profit_factor`/`sharpe_ratio`, xử lý bankruptcy & 4 bất biến đối soát), và `build_portfolio_leg_periodic_breakdown()` (Mức 2 với 3 mức fallback `exact_drifted_weight` / `target_weight_estimate` / `unavailable` + bất biến đối soát thứ 5).
- Nâng cấp `build_periodic_summary()` hỗ trợ `"Q"`, sửa carry-over `start_equity`, neo drawdown mở kỳ và chuẩn hóa UTC trong khi giữ 100% tương thích ngược key/signature cũ.
- Mở rộng `RunPortfolioBacktestUseCase` (`run_portfolio_backtest.py`) thu thập `attribution_data` theo từng bar trong `_combine_equity_curves_with_attribution()` (giữ `_combine_equity_curves()` tương thích ngược) và gắn vào `PortfolioRunResponse.attribution_data`.
- Nâng cấp `ReportConfig` và `_parse_report_config()` trong `quantsystem/config/runtime.py` với mặc định `period_mode="monthly"`, `period_display_style="table"` và validate fail-fast.

## 2. Danh Sách File Đã Sửa
- `quantsystem/domain/services/reporting.py` (`Modified`): Thêm `normalize_period_mode`, `build_periodic_breakdown`, `build_portfolio_leg_periodic_breakdown`; nâng cấp `build_periodic_summary` và helper nội bộ UTC/drawdown/reconciliation.
- `quantsystem/domain/services/__init__.py` (`Modified`): Export `normalize_period_mode`, `build_periodic_breakdown`, `build_portfolio_leg_periodic_breakdown`.
- `quantsystem/application/use_cases/run_portfolio_backtest.py` (`Modified`): Thêm `PortfolioRunResponse.attribution_data`, `_combine_equity_curves_with_attribution()`, `_empty_attribution_data()`, giữ `_combine_equity_curves()` tương thích ngược.
- `quantsystem/config/runtime.py` (`Modified`): Mở rộng `ReportConfig(period_mode="monthly", period_display_style="table")` và chuẩn hóa/validate trong `_parse_report_config()`.

## 3. Public Contracts & Signatures Cho Stage 2

### 3.1 `quantsystem/domain/services/reporting.py` (export qua `quantsystem.domain.services`)
- `normalize_period_mode(value: Optional[str], default: str = "monthly") -> str`
  - Aliases: `m|month|monthly -> "monthly"`, `q|quarter|quarterly -> "quarterly"`, `full|all|none -> "full"`. Sai -> `ValueError`.
- `build_periodic_summary(trades, equity_curve, initial_capital, frequency) -> List[Dict[str, Any]]`
  - Hỗ trợ `frequency` dạng `"M"`, `"Q"`, `"Y"` (và aliases `ME`/`QE`/`YE`/`monthly`/`quarterly`/`yearly`). Key kỳ tương ứng `"month"`, `"quarter"`, `"year"`.
- `build_periodic_breakdown(trades, equity_curve, drawdown_curve, initial_capital, final_capital, frequency="M", timeframe=None, periods_per_year=None, min_bars_for_sharpe=5, full_metrics=None, bar_rebalance_costs=None) -> Dict[str, Any]`
  - Trả về dict JSON-safe (`allow_nan=False`):
    - `mode` (`"monthly"|"quarterly"|"yearly"`), `frequency` (`"M"|"Q"|"Y"`), `period_count`
    - `periods`: list dict mỗi kỳ gồm `period`, `period_start`, `period_end`, `bars_count`, `is_partial`, `start_equity`, `end_equity`, `equity_change`, `period_return`, `cumulative_return`, `period_max_drawdown`, `global_max_drawdown`, `sharpe_ratio` (`Optional[float]`), `total_trades`, `opened_trades`, `carried_open_trades`, `winning_trades`, `losing_trades`, `win_rate`, `realized_pnl`, `unrealized_pnl_delta`, `gross_profit`, `gross_loss`, `profit_factor` (`Optional[float]`), `profit_factor_infinite` (`bool`), `expectancy`, `avg_r_multiple`, `commission`; chỉ thêm `rebalance_cost` khi `bar_rebalance_costs is not None` và `bankrupt: True` khi có phá sản.
    - `period_aggregates`: `positive_periods`, `negative_periods`, `flat_periods`, `positive_period_rate`, `avg_period_return`, `median_period_return`, `std_period_return`, `best_period`, `worst_period`, `max_consecutive_winning_periods`, `max_consecutive_losing_periods`.
    - `full_summary`: đầy đủ KPI hợp nhất toàn backtest (kể cả khi `0` lệnh đóng vẫn phản ánh đúng MTM `total_return` & `max_drawdown`, `profit_factor` JSON-safe + `profit_factor_infinite`).
    - `reconciliation`: `passed` + 4 nhóm đối soát (`compounded_return_from_periods`, `return_diff`, `sum_equity_changes`, `equity_diff`, `sum_period_closed_trades`, `unattributed_trades`, `realized_pnl_diff`, `min_global_drawdown_from_periods`, `drawdown_diff`).
- `build_portfolio_leg_periodic_breakdown(period_rows, frequency="M", leg_results=None, attribution_data=None) -> Dict[str, Any]`
  - Duck-typed trên `leg_results` (không phụ thuộc tầng `application`).
  - Trả về: `leg_attribution_method` (`"exact_drifted_weight"|"target_weight_estimate"|"unavailable"`), `leg_periods` (sắp theo `period` tăng dần, rồi `portfolio_pnl_contribution` giảm dần trong kỳ), `leg_attribution_reconciled` (`Optional[bool]`), `max_leg_attribution_pnl_diff` (`Optional[float]`).

### 3.2 `quantsystem/application/use_cases/run_portfolio_backtest.py`
- `PortfolioRunResponse.attribution_data: Dict[str, Any]` chứa:
  - `"leg_bar_pnl_contributions"`: `pd.DataFrame` (`index=combined_index`, `columns=leg_ids`)
  - `"leg_bar_weights"`: `pd.DataFrame` (`index=combined_index`, `columns=leg_ids`)
  - `"bar_rebalance_costs"`: `pd.Series` (`index=combined_index`)

### 3.3 `quantsystem/config/runtime.py`
- `ReportConfig`: thêm `period_mode: str = "monthly"` và `period_display_style: str = "table"`.
- `_parse_report_config()`: ưu tiên `reporting.params.period_mode` > `reporting.period_mode` > `"monthly"`; ưu tiên `reporting.params.period_display_style` > `reporting.period_display_style` > `"table"`.

## 4. Kết Quả Kiểm Chứng (Exit Gate)
- `compileall`: `PASS` (`main.py quantsystem tests`, exit code 0).
- `unittest`: `60/60 PASS` (`7.719s`, 0 regression).
- Smoke check toán học nội bộ: `PASS` (xác minh compounding/equity/trades/drawdown `< 1e-6` cho `M`/`Q`, cross-boundary trades, Level-2 portfolio 3-leg khác lịch giao dịch có `rebalance_cost_bps=25` `< 1e-6`, 3 mức fallback, short partial period, bankruptcy, empty equity, mixed tz-naive/UTC, `json.dumps(..., allow_nan=False)`, và `_parse_report_config`).

## 5. Lưu Ý Quan Trọng Cho Stage 2
- Trong `quantsystem/reporting/helpers/sections.py`, `build_periodic_report_section(...)` chỉ cần gọi `normalize_period_mode()`, `build_periodic_breakdown()`, và với portfolio gọi thêm `build_portfolio_leg_periodic_breakdown()` khi có `extras.get("portfolio_leg_results")` / `extras.get("portfolio_attribution_data")`.
- Khi gộp kết quả Mức 2 vào `periodic_report` của `PortfolioInstitutionalStandardReport`:
  - Gắn `leg_attribution_method` và `leg_periods` vào `periodic_report`.
  - Nếu `leg_attribution_method == "exact_drifted_weight"`: gắn `leg_attribution_reconciled` và `max_leg_attribution_pnl_diff` vào `periodic_report["reconciliation"]`, và cập nhật `reconciliation["passed"] = bool(reconciliation["passed"] and leg_attribution_reconciled)`.
- Với `single`/`paper`: không gắn `leg_attribution_method`, `leg_periods`, `rebalance_cost` (truyền `bar_rebalance_costs=None`).
- Giữ nguyên 100% các key cũ của `StrategyRunStandardReport` và `PortfolioInstitutionalStandardReport` để không vỡ `test_modular_reporting.py` và `test_portfolio_institutional_report.py`.
- Trong `visualization.py`, dùng logic carry-over (`initial_capital` kỳ 1 + `prev_end_eq` kỳ sau) cho `_periodic_returns(equity_curve, initial_capital, period_mode)` để sửa lỗi mất kỳ đầu tiên và chuyển panel `[1, 0]` giữa Monthly / Quarterly.
