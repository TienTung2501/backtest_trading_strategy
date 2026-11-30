# Handoff — Stage 00: Discovery & Detailed Plan

> File gọn ≤ 150 dòng làm đầu vào tối thiểu cho phiên Stage 1.

## 1. Tóm Tắt Đã Hoàn Thành
- Đã hoàn tất phân tích hiện trạng và chốt đặc tả **Approved v1.1** tại `docs/specs/periodic_backtest_reporting_spec.md` với đủ 4 quyết định từ người dùng (`monthly`/`quarterly` + luôn có `Full Summary` cuối cùng, mặc định `monthly`, Portfolio Phương án B 2 tầng, Dashboard panel chuyển Monthly/Quarterly gọn nhẹ).
- Đã khảo sát trực tiếp các file đích: `domain/services/reporting.py`, `performance_metrics.py`, `backtest_result.py`, `application/use_cases/run_portfolio_backtest.py`, `config/runtime.py`, `reporting/reports/*.py`, `reporting/helpers/sections.py`, `reporting/visualization.py`, `interfaces/cli/backtest_cli.py`, và bộ test reporting hiện có (`test_modular_reporting.py`, `test_portfolio_institutional_report.py`, `test_reporting_visualization.py`, `test_reporting_plugins.py`).
- Đã xác định 5 lỗ hổng toán tài chính cần xử lý (boundary `start_eq` carry-over, mất kỳ 1 ở chart, neo drawdown mở kỳ, chuẩn hóa UTC, JSON-safe `profit_factor` / bảo vệ Sharpe mẫu nhỏ).
- Đã lập Master Plan gồm 5 Stage thực thi (`Stage 1 -> Stage 2 -> Stage 3 -> Stage T -> Stage D`) tại `00_plan.md` và khởi tạo `progress.md`.

## 2. Danh Sách File Đã Tạo / Sửa
- `docs/specs/periodic_backtest_reporting_spec.md` (`New` / `Approved v1.1`): Đặc tả đầy đủ toán tài chính, schema, hiển thị 4 kênh và tiêu chí nghiệm thu.
- `docs/plans/20261130_periodic-backtest-reporting/00_plan.md` (`New`): Master Plan, Architecture Mapping & Gap Analysis, phân rã Stage 1, 2, 3, T, D.
- `docs/plans/20261130_periodic-backtest-reporting/progress.md` (`New`): Bảng tiến độ sống & Decision Log.
- `docs/plans/20261130_periodic-backtest-reporting/handoff_stage_00.md` (`New`): Tài liệu bàn giao cho Stage 1.
- *(Chưa sửa bất kỳ file code hay test nào theo đúng luật Stage 0.)*

## 3. Contracts & Signatures Cho Stage Kế Tiếp (Stage 1)
Stage 1 chỉnh đúng **4 file** sau:

1. `quantsystem/domain/services/reporting.py`:
   - `normalize_period_mode(value: Optional[str], default: str = "monthly") -> str`:
     - Map aliases case-insensitive (`m`/`month`/`monthly` -> `"monthly"`, `q`/`quarter`/`quarterly` -> `"quarterly"`, `full`/`all`/`none` -> `"full"`). Giá trị lạ -> `ValueError`.
   - Nâng cấp `build_periodic_summary(trades, equity_curve, initial_capital, frequency)`:
     - Hỗ trợ `"M"` (`YYYY-MM`, key `"month"`), `"Q"` (`YYYY-Q{1..4}`, key `"quarter"`), `"Y"` (`YYYY`, key `"year"`).
     - Chuẩn hóa UTC cho `equity_curve.index` và `trade.exit_time`.
     - Sửa boundary carry-over: kỳ 1 dùng `initial_capital` (nếu > 0), kỳ `k > 1` dùng `prev_end_equity`; neo drawdown mở kỳ `[start_eq, *eq_slice]`.
   - Thêm `build_periodic_breakdown(trades, equity_curve, drawdown_curve, initial_capital, final_capital, frequency, timeframe=None, periods_per_year=None, min_bars_for_sharpe=5, full_metrics=None, bar_rebalance_costs=None) -> Dict[str, Any]`:
     - Trả về đúng schema `periodic_report` (Spec Mục 4.2C): `mode`, `frequency`, `period_count`, `periods` (đủ `period`, `period_start`, `period_end`, `bars_count`, `is_partial`, `start_equity`, `end_equity`, `equity_change`, `period_return`, `cumulative_return`, `period_max_drawdown`, `global_max_drawdown`, `sharpe_ratio`, `total_trades`, `opened_trades`, `carried_open_trades`, `winning_trades`, `losing_trades`, `win_rate`, `realized_pnl`, `unrealized_pnl_delta`, `gross_profit`, `gross_loss`, `profit_factor`, `profit_factor_infinite`, `expectancy`, `avg_r_multiple`, `commission`, tùy chọn `rebalance_cost` & `bankrupt`), `period_aggregates`, `full_summary`, `reconciliation` (4 bất biến cơ bản).
     - `profit_factor = None` + `profit_factor_infinite = True` khi `gross_loss == 0 and gross_profit > 0`; `sharpe_ratio = None` khi `< min_bars_for_sharpe` returns hoặc `std == 0` hoặc `start_equity <= 0`.
   - Thêm `build_portfolio_leg_periodic_breakdown(period_rows, frequency, leg_results=None, attribution_data=None) -> Dict[str, Any]`:
     - Hỗ trợ 3 chế độ: `"exact_drifted_weight"` (từ `attribution_data` + `leg_results`), `"target_weight_estimate"` (khi chỉ có `leg_results`), `"unavailable"` (khi không có dữ liệu leg equity).
     - Trả về `leg_attribution_method`, `leg_periods`, `leg_attribution_reconciled`, `max_leg_attribution_pnl_diff`.
2. `quantsystem/domain/services/__init__.py`:
   - Export `normalize_period_mode`, `build_periodic_breakdown`, `build_portfolio_leg_periodic_breakdown`.
3. `quantsystem/application/use_cases/run_portfolio_backtest.py`:
   - Mở rộng `PortfolioRunResponse` thêm `attribution_data: Dict[str, Any] = field(default_factory=dict)`.
   - Cập nhật `_combine_equity_curves(...)` (hoặc tạo helper `_combine_equity_curves_with_attribution(...)`, giữ `_combine_equity_curves` tương thích nếu cần) để ghi nhận chính xác tại mỗi bar `ts`:
     - `leg_bar_weights.loc[ts, leg_id] = weights[leg_id]` *(trọng số pre-bar sau rebalance nếu có)*.
     - `leg_bar_pnl_contributions.loc[ts, leg_id] = equity_after_rebal * weights[leg_id] * row[leg_id]`.
     - `bar_rebalance_costs.loc[ts] = equity_before_rebal - equity_after_rebal`.
4. `quantsystem/config/runtime.py`:
   - Mở rộng `ReportConfig`: thêm `period_mode: str = "monthly"`, `period_display_style: str = "table"`.
   - Trong `_parse_report_config()`: đọc `reporting.period_mode` và `reporting.params.period_mode` (ưu tiên `params` nếu có), chuẩn hóa qua `normalize_period_mode(...)`; đọc `period_display_style` (`"table" | "detailed"`, raise `ValueError` nếu sai).

## 4. Kết Quả Kiểm Chứng (Exit Gate)
- `compileall`: `N/A` (Stage 0 chỉ lập kế hoạch, không sửa source code).
- `unittest`: `N/A`.
- Kiểm chứng bổ sung: Đã đối chiếu trực tiếp `test_portfolio_institutional_report.py` để thiết kế cơ chế graceful fallback khi thiếu `attribution_data`.

## 5. Lưu Ý Quan Trọng Cho Stage 1
- Không sửa `run.yaml`, `run_portfolio_trendfollowing_research.yaml`, `storage/candles/`, hay `quantsystem/strategy/legacy/`.
- Đảm bảo kiểm chứng `.\.venv\Scripts\python.exe -m compileall -q main.py quantsystem tests` và `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v` trước khi ghi `handoff_stage_01.md`.

## 6. Prompt Khởi Chạy Phiên Tiếp Theo (`Stage 1`)

```text
Áp dụng skill staged-task-execution. Tiếp tục thực hiện **Stage 1: Domain Periodic Engine, Portfolio Attribution & Config** cho task `docs/plans/20261130_periodic-backtest-reporting/`.
Chỉ đọc `progress.md`, mục Stage 1 trong `00_plan.md` và `handoff_stage_00.md`, thực hiện đúng phạm vi Stage 1, chạy Exit Gate, ghi `handoff_stage_01.md` rồi dừng lại.
```
