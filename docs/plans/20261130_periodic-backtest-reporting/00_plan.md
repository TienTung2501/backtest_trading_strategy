# Master Plan: Chế Độ Báo Cáo Theo Kỳ (Monthly / Quarterly) & Tổng Hợp Cuối Kỳ

- **Task Slug**: `20261130_periodic-backtest-reporting`
- **Spec / Nguồn yêu cầu**: `docs/specs/periodic_backtest_reporting_spec.md` (Approved v1.1 — 2026-11-30)
- **Mục tiêu**: Nâng cấp hệ thống reporting của `QuantSystem` để hỗ trợ đầy đủ **2 chế độ theo kỳ (`monthly` mặc định, `quarterly` Q1–Q4)** và tùy chọn rút gọn `full`, đảm bảo:
  1. Hiển thị kết quả lần lượt **từng tháng hoặc từng quý trước $\rightarrow$ cuối cùng luôn tổng hợp kết quả toàn bộ backtest (`Full Backtest Consolidated Summary`)** kèm kiểm chứng đối soát tự động.
  2. Khắc phục triệt để các lỗ hổng toán tài chính liên kỳ (`start_eq` carry-over, neo drawdown mở kỳ, chuẩn hóa UTC, JSON-safe `profit_factor`, bảo vệ Sharpe mẫu nhỏ, sửa mất kỳ đầu tiên trong biểu đồ).
  3. Hỗ trợ thiết kế 2 tầng cho `portfolio` (Phương án B): **Mức 1 (Portfolio-level)** gọn sạch trên Terminal & `README.md`, đồng thời lưu **Mức 2 (Per-Leg Attribution theo kỳ chính xác theo trọng số trôi từng bar)** trong JSON & CSV riêng (`*_periods_<mode>_legs.csv`).
  4. Panel lợi nhuận định kỳ trong `*_dashboard.<fmt>` tự động chuyển giữa **Monthly Returns (%)** và **Quarterly Returns (%)**.
- **Ràng buộc cốt lõi**:
  - Tuân thủ nghiêm Clean Architecture (`interfaces -> application -> domain`, `reporting -> domain`), giữ nguyên kiến trúc 1 tầng của `quantsystem/reporting/`.
  - Tuân thủ `.agents/rules/quant-numerical-and-financial-integrity.md` (đồng nhất thức compounding, bảo toàn equity, bảo toàn lệnh & realized PnL, drawdown mark-to-market, chống `Inf`/`NaN`).
  - Bảo toàn 100% tương thích ngược với các key report hiện có và toàn bộ unit test cũ (`tests/test_modular_reporting.py`, `tests/test_portfolio_institutional_report.py`, `tests/test_reporting_visualization.py`, `tests/test_reporting_plugins.py`).
  - Không chạm vùng cấm trong `GEMINI.md` (`storage/candles/`, `.env*`, `live_execution.py`, `quantsystem/strategy/legacy/`, `run.yaml`, `run_portfolio_trendfollowing_research.yaml`).

---

## 1. Architecture Mapping & Gap Analysis

| Mục yêu cầu | Layer / File hiện có | Trạng thái (`Reuse` / `Extend` / `New`) | Thay đổi dự kiến |
| :--- | :--- | :---: | :--- |
| Chuẩn hóa `period_mode`, phân kỳ `M`/`Q`/`Y` (carry-over equity, MTM drawdown, cross-boundary trades, reconciliation) & Mức 2 Portfolio leg attribution | `quantsystem/domain/services/reporting.py`, `quantsystem/domain/services/__init__.py` | `Extend` | Thêm `normalize_period_mode()`, `build_periodic_breakdown()`, `build_portfolio_leg_periodic_breakdown()`; nâng cấp `build_periodic_summary()` hỗ trợ `"Q"` + sửa carry-over `start_eq` & UTC. |
| Ghi nhận đóng góp PnL từng leg & chi phí rebalance theo từng bar cho Mức 2 Portfolio | `quantsystem/application/use_cases/run_portfolio_backtest.py` | `Extend` | Mở rộng `_combine_equity_curves()` trả thêm `attribution_data` (`leg_bar_pnl_contributions`, `leg_bar_weights`, `bar_rebalance_costs`) gắn vào `PortfolioRunResponse.attribution_data`. |
| Cấu hình `reporting.period_mode` & `period_display_style` trong YAML | `quantsystem/config/runtime.py` | `Extend` | Bổ sung `period_mode: str = "monthly"` và `period_display_style: str = "table"` vào `ReportConfig`; parse + validate fail-fast trong `_parse_report_config()`. |
| Helper lắp ghép section `periodic_report` dùng chung | `quantsystem/reporting/helpers/sections.py`, `quantsystem/reporting/helpers/__init__.py` | `Extend` | Thêm `build_periodic_report_section(...)`; mở rộng `build_standard_sections(...)` hỗ trợ thêm `include_quarterly` khi cần. |
| Tích hợp `periodic_report` vào 2 report chuẩn | `quantsystem/reporting/reports/strategy_run_standard.py`, `quantsystem/reporting/reports/portfolio_institutional_standard.py` | `Extend` | Xuất `periodic_report` (và key `quarterly` khi ở chế độ quý), giữ nguyên 100% các key cũ. `PortfolioInstitutionalStandardReport` bổ sung `leg_periods` + fallback an toàn khi thiếu `attribution_data`. |
| Chuyển panel return trên Dashboard giữa Monthly / Quarterly & sửa mất kỳ 1 | `quantsystem/reporting/visualization.py` | `Extend` | Thêm tham số `period_mode: str = "monthly"` vào `save_backtest_visualizations()` & `_save_performance_dashboard()`; thay `_monthly_returns()` bằng `_periodic_returns(equity_curve, initial_capital, period_mode)`. |
| Định dạng Terminal Mức 1 (Table / Detailed), `README.md` Mức 1 và DataFrame CSV (Mức 1 + Mức 2) | `quantsystem/interfaces/cli/report_formatter.py` | `New` | Tách module formatter thuần cho CLI/Markdown/CSV để tránh phình `backtest_cli.py` (1.211 dòng) và dễ unit-test độc lập. |
| CLI flags `--report-period`, `--report-style`, truyền attribution, in Terminal, lưu `README.md` & CSV theo kỳ | `quantsystem/interfaces/cli/backtest_cli.py` | `Extend` | Bổ sung flag & override, gọi `report_formatter`, truyền `portfolio_leg_results` + `portfolio_attribution_data` vào `ReportContext.extras`, lưu `*_periods_<mode>.csv` (+ `*_periods_<mode>_legs.csv` cho portfolio). |
| Kiểm thử nghiệm thu toàn diện & chạy thực nghiệm CLI | `tests/test_periodic_reporting.py` | `New` | 6 nhóm unit test theo Spec Mục 7.1 + chạy thực nghiệm trên dữ liệu thực `single` & `portfolio` ở cả `monthly` & `quarterly`. |

---

## 2. Xung Đột Tiềm Ẩn & Quyết Định Thiết Kế

1. **Tương thích ngược với `test_portfolio_institutional_report.py` khi không có `attribution_data`**:
   - *Vấn đề*: Test hiện có chỉ truyền `extras["portfolio_legs"]` (dict tóm tắt) mà không có `PortfolioLegResult` hay chuỗi equity từng leg.
   - *Phương án chốt*: `build_portfolio_leg_periodic_breakdown()` hỗ trợ 3 mức graceful degradation: (1) `"exact_drifted_weight"` khi có đầy đủ `portfolio_attribution_data` + `portfolio_leg_results`; (2) `"target_weight_estimate"` khi có `portfolio_leg_results` nhưng không có bar-level attribution; (3) `"unavailable"` (`leg_periods = []`) khi chỉ có dict summary như test cũ. Không bao giờ crash.
2. **Bảo toàn đồng nhất thức toán học khi `equity_curve` bắt đầu bằng `initial_capital` hoặc đã biến động ở bar 0**:
   - *Vấn đề*: Tùy chiến lược/use-case, giá trị `equity_curve.iloc[0]` có thể bằng `initial_capital` (chưa vào lệnh) hoặc đã khác `initial_capital` (có lệnh/rebalance bar đầu).
   - *Phương án chốt*: Neo `start_equity` của kỳ 1 bằng `initial_capital` (nếu `initial_capital > 0`, ngược lại lấy `equity_curve.iloc[0]`), và neo `start_equity` của mọi kỳ $k > 1$ bằng đúng `end_equity` của kỳ $k-1$. Khi tính `period_max_drawdown` và `sharpe_ratio` kỳ $k$, prepend `start_equity` trước chuỗi điểm của kỳ $k$ để không bỏ sót biến động bar đầu kỳ.
3. **JSON-safe `profit_factor` & `sharpe_ratio` ở kỳ ngắn**:
   - *Vấn đề*: Python `json.dump` mặc định in `Infinity` / `NaN` không chuẩn JSON.
   - *Phương án chốt*: Trong `periodic_report`, `profit_factor` trả về `None` kèm `profit_factor_infinite: True` khi `gross_loss == 0 and gross_profit > 0` (hiển thị `"INF"` trên Terminal/Markdown/CSV); `sharpe_ratio` trả về `None` khi số return `< min_bars_for_period_sharpe` (mặc định `5`) hoặc `std == 0` (hiển thị `"n/a"`). Giữ hành vi hàm cũ `build_periodic_summary()` không đổi kiểu trả về nếu test cũ phụ thuộc.
4. **Không ghi đè `run.yaml` / `run_portfolio_trendfollowing_research.yaml`**:
   - *Vấn đề*: Hai file cấu hình nghiên cứu nằm trong vùng hạn chế sửa đổi (`GEMINI.md` §5.5).
   - *Phương án chốt*: Đặt mặc định `period_mode: str = "monthly"` trực tiếp tại `ReportConfig` trong `quantsystem/config/runtime.py` nên mọi lần chạy mặc định đều tự động áp dụng chế độ `monthly` $\rightarrow$ `Full Summary` mà không cần chỉnh file YAML nghiên cứu của người dùng.
5. **Tránh phình `backtest_cli.py`**:
   - *Phương án chốt*: Tách toàn bộ hàm trình bày Terminal, Markdown bảng kỳ và tạo DataFrame CSV (gồm dòng `TOTAL` cuối bảng) sang `quantsystem/interfaces/cli/report_formatter.py`; `backtest_cli.py` chỉ điều phối wiring gọn nhẹ.

---

## 3. Phân Rã Theo Stage (Mỗi Stage = 1 Phiên Chat)

### Stage 1: Domain Periodic Engine, Portfolio Attribution & Config *(Code Slice 1)*
- **Mục tiêu**: Triển khai toàn bộ lõi tính toán phân kỳ chuẩn toán tài chính ở Domain (`M`/`Q`/`Y`, carry-over, MTM drawdown, cross-boundary trades, 5 bất biến đối soát, Mức 2 Portfolio leg attribution), mở rộng `RunPortfolioBacktestUseCase` thu thập bar-level contributions, và nâng cấp `ReportConfig`.
- **Files in Scope** *(4 file)*:
  - `quantsystem/domain/services/reporting.py`
  - `quantsystem/domain/services/__init__.py`
  - `quantsystem/application/use_cases/run_portfolio_backtest.py`
  - `quantsystem/config/runtime.py`
- **Public Contracts / Interfaces tạo ra**:
  - `normalize_period_mode(value: Optional[str], default: str = "monthly") -> str` (trả về `"monthly" | "quarterly" | "full"`, fail-fast `ValueError` nếu sai).
  - `build_periodic_breakdown(trades, equity_curve, drawdown_curve, initial_capital, final_capital, frequency, timeframe=None, periods_per_year=None, min_bars_for_sharpe=5, full_metrics=None, bar_rebalance_costs=None) -> Dict[str, Any]`.
  - `build_portfolio_leg_periodic_breakdown(period_rows, frequency, leg_results=None, attribution_data=None) -> Dict[str, Any]` (trả `leg_attribution_method`, `leg_periods`, `leg_attribution_reconciled`, `max_leg_attribution_pnl_diff`).
  - `PortfolioRunResponse.attribution_data: Dict[str, Any]` (chứa `leg_bar_pnl_contributions: pd.DataFrame`, `leg_bar_weights: pd.DataFrame`, `bar_rebalance_costs: pd.Series`).
  - `ReportConfig.period_mode: str = "monthly"` & `ReportConfig.period_display_style: str = "table"`.
- **Exit Gate**: `compileall` pass + toàn bộ unit test hiện có (`unittest discover`) pass không regression + ghi `handoff_stage_01.md` + cập nhật `progress.md`.

### Stage 2: Reporting Plugins & Dashboard Visualization *(Code Slice 2)*
- **Mục tiêu**: Nối `periodic_report` (và `quarterly` khi ở chế độ quý) vào `helpers/sections.py`, `StrategyRunStandardReport`, `PortfolioInstitutionalStandardReport` (kèm Mức 2 `leg_periods` + fallback an toàn); cập nhật `visualization.py` tự chuyển panel return giữa Monthly / Quarterly và sửa lỗi mất kỳ đầu tiên.
- **Files in Scope** *(5 file)*:
  - `quantsystem/reporting/helpers/sections.py`
  - `quantsystem/reporting/helpers/__init__.py`
  - `quantsystem/reporting/reports/strategy_run_standard.py`
  - `quantsystem/reporting/reports/portfolio_institutional_standard.py`
  - `quantsystem/reporting/visualization.py`
- **Phụ thuộc đầu vào**: `handoff_stage_01.md`
- **Public Contracts / Interfaces tạo ra**:
  - `build_periodic_report_section(result, metrics, period_mode, min_bars_for_sharpe=5, extras=None) -> Optional[Dict[str, Any]]`.
  - `StrategyRunStandardReport` & `PortfolioInstitutionalStandardReport`: hỗ trợ `params["period_mode"]`, `params["min_bars_for_period_sharpe"]`, trả về `"periodic_report"` (khi `period_mode != "full"`) và `"quarterly"` (khi `period_mode == "quarterly"`).
  - `save_backtest_visualizations(..., period_mode: str = "monthly") -> List[Path]` với panel `[1, 0]` tự chuyển giữa Monthly / Quarterly và đủ cả kỳ đầu tiên.
- **Exit Gate**: `compileall` pass + toàn bộ unit test hiện có pass không regression + ghi `handoff_stage_02.md` + cập nhật `progress.md`.

### Stage 3: CLI Integration, Terminal Formatter, README & Periodic CSV *(Code Slice 3)*
- **Mục tiêu**: Tạo module `report_formatter.py` và tích hợp vào `backtest_cli.py`: thêm CLI flags (`--report-period`, `--report-style`), hiển thị Terminal Mức 1 (bảng từng tháng/quý hoặc block chi tiết $\rightarrow$ phân phối kỳ $\rightarrow$ Full Summary + Reconciliation ở cuối), cập nhật `README.md` theo đúng trình tự kỳ $\rightarrow$ tổng, xuất CSV Mức 1 (`*_periods_<mode>.csv` có dòng `TOTAL`) + CSV Mức 2 (`*_periods_<mode>_legs.csv` cho portfolio), và truyền `period_mode` sang `save_backtest_visualizations()`.
- **Files in Scope** *(2 file)*:
  - `quantsystem/interfaces/cli/report_formatter.py` *(New)*
  - `quantsystem/interfaces/cli/backtest_cli.py`
- **Phụ thuộc đầu vào**: `handoff_stage_02.md`
- **Public Contracts / Interfaces tạo ra**:
  - CLI flags: `--report-period {monthly,quarterly,full}`, `--report-style {table,detailed}`.
  - `report_formatter`: `format_periodic_console_report(payload, style="table") -> str`, `build_periodic_readme(payload) -> str`, `periodic_rows_to_dataframe(periodic_report) -> pd.DataFrame`, `leg_periodic_rows_to_dataframe(periodic_report) -> pd.DataFrame`.
  - Artifact keys: `payload["artifacts"]["periodic_csv"]`, và với portfolio `payload["artifacts"]["periodic_legs_csv"]`.
- **Exit Gate**: `compileall` pass + toàn bộ unit test hiện có pass không regression + smoke test CLI `--help` xác nhận flag mới + ghi `handoff_stage_03.md` + cập nhật `progress.md`.

### Stage T: Verification, Acceptance Tests & Real-Data CLI Smoke Test *(Phiên Test riêng)*
- **Mục tiêu**: Viết bộ unit test nghiệm thu 6 nhóm tại `tests/test_periodic_reporting.py` phủ toàn bộ Spec Mục 7.1, chạy full test suite, và chạy thử CLI thực tế trên dữ liệu sẵn có cho cả `single` và `portfolio` ở các chế độ `monthly`, `quarterly`, `full` (ghi kết quả vào thư mục tạm hoặc kiểm tra artifact rồi dọn gọn nếu cần).
- **Files in Scope**:
  - `tests/test_periodic_reporting.py` *(New)*
- **Acceptance Criteria**:
  1. Compounding & Accounting Conservation (`monthly` & `quarterly`): sai số return, equity delta, closed trades, realized PnL, global DD `< 1e-6`.
  2. Cross-Boundary Trade Attribution (`opened_trades`, `carried_open_trades`, `total_trades`, `unrealized_pnl_delta`).
  3. Portfolio Level-2 Attribution Conservation ($\sum_i \text{Contribution\$}_{i,k} - \text{RebalanceCost}_k == \Delta E_k$ sai số `< 1e-6`), kiểm tra cả fallback `target_weight_estimate` & `unavailable`, kiểm tra CSV `*_periods_<mode>_legs.csv` và kiểm tra Terminal/`README.md` giữ gọn Mức 1.
  4. Edge cases: 0 trades, 100% win (`profit_factor=None`, `profit_factor_infinite=True`), flat equity, short partial period (`sharpe_ratio=None`), bankruptcy (`equity <= 0`), tz-naive/UTC mixed, strict JSON (`allow_nan=False`).
  5. Config/CLI/README/CSV/Visualization integration: thứ tự in kỳ **trước** Full Summary, dòng `TOTAL` cuối CSV, dashboard vẽ Quarterly & không mất kỳ 1.
  6. Regression: 100% unit tests trong `tests/` PASS.
- **Exit Gate**: Toàn bộ `unittest discover` PASS 100% + bảng kết quả thực nghiệm CLI trong `handoff_stage_test.md` + cập nhật `progress.md`.

### Stage D: Architecture Review & Documentation *(Phiên Tài liệu riêng)*
- **Mục tiêu**: Review toàn diện tuân thủ Clean Architecture, Numerical & Financial Integrity, tương thích ngược, vùng cấm và type hints; cập nhật trạng thái Spec sang `Implemented` và đồng bộ tài liệu hướng dẫn người dùng.
- **Files in Scope**:
  - `docs/specs/periodic_backtest_reporting_spec.md`
  - `docs/modular_reporting_implementation_report_20260406.md` *(hoặc cập nhật mục lục `docs/muc_luc_tai_lieu_20260406.md` và hướng dẫn sử dụng tương ứng)*
- **Exit Gate**: Checklist review đạt `READY_TO_COMMIT` + `handoff_stage_docs.md` + đánh dấu `DONE` toàn bộ `progress.md`.
