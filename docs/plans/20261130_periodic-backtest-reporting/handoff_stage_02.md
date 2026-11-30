# Handoff — Stage 02: Reporting Plugins & Dashboard Visualization

> File gọn ≤ 150 dòng làm đầu vào tối thiểu cho phiên Stage 3.

## 1. Tóm Tắt Đã Hoàn Thành
- Mở rộng `quantsystem/reporting/helpers/sections.py` và export qua `quantsystem/reporting/helpers/__init__.py`:
  - Thêm `build_periodic_report_section(...)` nối trực tiếp vào `normalize_period_mode()`, `build_periodic_breakdown()` và `build_portfolio_leg_periodic_breakdown()` của tầng Domain (giữ đúng chiều phụ thuộc `reporting -> domain`).
  - Mở rộng `build_standard_sections(...)` thêm `include_quarterly: bool = False`, `quarterly_frequency: str = "Q"` (giữ 100% tương thích ngược chữ ký cũ).
- Nâng cấp `StrategyRunStandardReport` và `PortfolioInstitutionalStandardReport`:
  - Hỗ trợ `params["period_mode"]` (mặc định `"monthly"`, validate fail-fast qua `normalize_period_mode`) và `params["min_bars_for_period_sharpe"]` (mặc định `5`).
  - Tự động bổ sung `periodic_report` khi `period_mode in {"monthly", "quarterly"}` và bổ sung `quarterly` khi `period_mode == "quarterly"` (hoặc `include_quarterly=True`). Khi `period_mode == "full"`, không thêm `periodic_report` và giữ nguyên 100% các key cũ.
  - Với `single`/`paper`, tuyệt đối không gắn `leg_attribution_method`, `leg_periods`, `rebalance_cost`.
  - Với `PortfolioInstitutionalStandardReport`, gắn Mức 2 (`leg_attribution_method`, `leg_periods`) cùng fallback 3 mức (`exact_drifted_weight` / `target_weight_estimate` / `unavailable`); khi `exact_drifted_weight` thì gắn thêm `leg_attribution_reconciled`, `max_leg_attribution_pnl_diff` vào `periodic_report["reconciliation"]` và cập nhật `reconciliation["passed"]`.
- Nâng cấp `quantsystem/reporting/visualization.py`:
  - Thêm tham số `period_mode: Optional[str] = "monthly"` vào `save_backtest_visualizations()` và `_save_performance_dashboard()`.
  - Thay thế logic `pct_change().dropna()` bằng `_periodic_returns(equity_curve, initial_capital, period_mode)` dùng carry-over (`initial_capital` kỳ 1 + `prev_end_eq` kỳ sau), sửa triệt để lỗi mất kỳ đầu tiên và bảo vệ phá sản (`start_eq <= 0`).
  - Panel `[1, 0]` của `*_dashboard.<fmt>` tự chuyển giữa **Monthly Returns (%)** (`YYYY-MM`) và **Quarterly Returns (%)** (`YYYY-Q1..Q4`) với trục nhãn rời rạc gọn, không chồng chữ. Giữ `_monthly_returns()` làm wrapper tương thích ngược.

## 2. Danh Sách File Đã Sửa
- `quantsystem/reporting/helpers/sections.py` (`Modified`): Thêm `build_periodic_report_section()`, mở rộng `build_standard_sections()` thêm `include_quarterly`/`quarterly_frequency`.
- `quantsystem/reporting/helpers/__init__.py` (`Modified`): Export `build_periodic_report_section`.
- `quantsystem/reporting/reports/strategy_run_standard.py` (`Modified`): Thêm `period_mode`, `min_bars_for_period_sharpe`, `include_quarterly`/`quarterly_frequency` vào `default_params` và xuất `periodic_report`/`quarterly`.
- `quantsystem/reporting/reports/portfolio_institutional_standard.py` (`Modified`): Thêm `period_mode`, `min_bars_for_period_sharpe`, `include_quarterly`/`quarterly_frequency` và gắn Mức 2 `leg_periods` + reconciliation.
- `quantsystem/reporting/visualization.py` (`Modified`): Thêm `period_mode` vào `save_backtest_visualizations()` & `_save_performance_dashboard()`, thêm `_periodic_returns()`, `_format_period_axis()`, `_safe_float()`, `_safe_int()`.

## 3. Public Contracts & Signatures Cho Stage 3

### 3.1 `quantsystem/reporting/helpers/sections.py`
- `build_periodic_report_section(result: BacktestResult, metrics: Dict[str, Any], period_mode: Optional[str] = "monthly", min_bars_for_sharpe: int = 5, extras: Optional[Dict[str, Any]] = None, include_portfolio_legs: bool = False) -> Optional[Dict[str, Any]]`
  - Trả về `None` khi `period_mode` chuẩn hóa về `"full"`.
  - Đọc từ `extras` (nếu là portfolio):
    - `extras["portfolio_leg_results"]`: danh sách `PortfolioLegResult`
    - `extras["portfolio_attribution_data"]`: `PortfolioRunResponse.attribution_data` (`leg_bar_pnl_contributions`, `leg_bar_weights`, `bar_rebalance_costs`)
- `build_standard_sections(trades, equity_curve, initial_capital, include_monthly, include_yearly, monthly_frequency, yearly_frequency, include_quarterly: bool = False, quarterly_frequency: str = "Q") -> Dict[str, Any]`

### 3.2 `StrategyRunStandardReport` & `PortfolioInstitutionalStandardReport`
- `default_params` bổ sung:
  - `"period_mode": "monthly"`
  - `"min_bars_for_period_sharpe": 5`
  - `"include_quarterly": False`
  - `"quarterly_frequency": "Q"`
- Output keys:
  - Giữ nguyên 100% key cũ (`overview`, `signal_timeline`, `trade_details`, `symbol_summary`, `monthly`, `yearly`, `execution_quality`, `portfolio_construction`, `portfolio_legs`, `portfolio_risk_review`).
  - Khi `period_mode == "monthly"`: thêm `reports["periodic_report"]` (`mode == "monthly"`, `frequency == "M"`).
  - Khi `period_mode == "quarterly"`: thêm `reports["periodic_report"]` (`mode == "quarterly"`, `frequency == "Q"`) và `reports["quarterly"]`.
  - Khi `period_mode == "full"`: không có `reports["periodic_report"]`.

### 3.3 `quantsystem/reporting/visualization.py`
- `save_backtest_visualizations(result, metrics, out_dir, run_slug, chart_format="png", dpi=140, period_mode: Optional[str] = "monthly") -> List[Path]`
- `_periodic_returns(equity_curve: pd.Series, initial_capital: float = 0.0, period_mode: str = "monthly") -> pd.Series`
  - Trả về `pd.Series` với index chuỗi `"YYYY-MM"` (monthly/full) hoặc `"YYYY-Q1..Q4"` (quarterly), đầy đủ cả kỳ đầu tiên.

## 4. Kết Quả Kiểm Chứng (Exit Gate)
- `compileall`: `PASS` (`main.py quantsystem tests`, exit code 0).
- `unittest`: `60/60 PASS` (`4.682s`, 0 regression).
- Smoke check Stage 2: `PASS` — xác minh `StrategyRunStandardReport` (`monthly`/`quarterly`/`full`/invalid `ValueError`), `PortfolioInstitutionalStandardReport` (cả 3 mức fallback `exact_drifted_weight` `< 1e-6`, `target_weight_estimate`, `unavailable`), `json.dumps(periodic_report, allow_nan=False)`, `_periodic_returns` (compounding khớp `< 1e-9`, đủ kỳ đầu, single-bar, bankruptcy), và `save_backtest_visualizations` cho cả 3 chế độ.

## 5. Lưu Ý Quan Trọng Cho Stage 3
- Trong `backtest_cli.py`:
  - Giải quyết `period_mode` theo đúng thứ tự ưu tiên: CLI `--report-period` > `reporting.params.period_mode` > `reporting.period_mode` > `"monthly"` (dùng `normalize_period_mode()` để fail-fast).
  - Truyền `period_mode` đã chuẩn hóa vào `report_params["period_mode"]` trước khi gọi `run_report(...)` và vào `save_backtest_visualizations(..., period_mode=period_mode)`.
  - Ở `portfolio` mode, gắn thêm `extras["portfolio_leg_results"] = portfolio_resp.legs` và `extras["portfolio_attribution_data"] = portfolio_resp.attribution_data` vào `ReportContext.extras` để kích hoạt Mức 2 `exact_drifted_weight`.
- Lưu ý JSON-safety: bản thân `periodic_report` luôn vượt qua `json.dumps(..., allow_nan=False)`, nhưng các mục cũ (`overview["profit_factor"]`, `symbol_summary`, `metrics["profit_factor"]`) vẫn có thể chứa `float("inf")` khi 100% lệnh thắng — Stage 3 cần lưu ý sanitize nếu áp dụng strict JSON khi ghi `*_summary.json`.
- Giữ Terminal (`stdout`) và `README.md` ở **Mức 1 (Portfolio-level)** cho portfolio; xuất Mức 2 (`periodic_report["leg_periods"]`) ra `*_periods_<mode>_legs.csv` và ghi đường dẫn tại `payload["artifacts"]["periodic_legs_csv"]` (kèm `payload["artifacts"]["periodic_csv"]` cho Mức 1 có dòng `TOTAL` ở cuối).
