# Handoff — Stage 03: CLI Integration, Terminal Formatter, README & Periodic CSV

> File gọn ≤ 150 dòng làm đầu vào tối thiểu cho phiên Stage T (Verification & Acceptance Tests).

## 1. Tóm Tắt Đã Hoàn Thành
- Tạo module thuần `quantsystem/interfaces/cli/report_formatter.py` tách toàn bộ logic trình bày Terminal, Markdown README và xuất DataFrame CSV khỏi `backtest_cli.py`:
  - `format_periodic_console_report(payload, style="table") -> str`: Hiển thị tuần tự từng kỳ (kiểu `"table"` dùng `tabulate(..., tablefmt="presto", disable_numparse=True)` có fallback ASCII thuần, hoặc kiểu `"detailed"` theo block chi tiết từng kỳ) $\rightarrow$ phân phối kỳ (`PERIOD DISTRIBUTION`) $\rightarrow$ luôn chốt bằng `FULL BACKTEST CONSOLIDATED SUMMARY` + dòng `Reconciliation` ở cuối cùng. Hiển thị `"INF"` khi `profit_factor_infinite=True` và `"n/a"` khi `sharpe_ratio is None`. Với `portfolio`, giữ gọn **Mức 1** trên stdout và chỉ thêm 1 dòng ghi chú đường dẫn CSV Mức 2 (`periodic_legs_csv`) nếu có.
  - `build_periodic_readme(payload) -> str`: Xuất `README.md` đúng thứ tự Spec §5.2 (`1) Run Profile` $\rightarrow$ `2) Periodic Breakdown (Monthly/Quarterly)` $\rightarrow$ `3) Period Distribution Diagnostics` $\rightarrow$ `4) Full Backtest Consolidated Summary` + Reconciliation + ghi chú CSV Mức 1/Mức 2 $\rightarrow$ `5) Execution Quality` $\rightarrow$ `6) Institutional Risk Notes & Suggested Next Checks`). Portfolio giữ gọn Mức 1.
  - `periodic_rows_to_dataframe(periodic_report) -> pd.DataFrame`: Xuất bảng Mức 1 với 1 dòng tổng hợp `TOTAL` ở dòng cuối cùng (`profit_factor="INF"` khi infinite, tự động bổ sung `rebalance_cost` / `bankrupt` nếu có).
  - `leg_periodic_rows_to_dataframe(periodic_report) -> pd.DataFrame`: Xuất bảng Mức 2 `leg_periods` cho portfolio, sắp xếp `period` tăng dần rồi `portfolio_pnl_contribution` giảm dần trong mỗi kỳ.
- Nâng cấp `quantsystem/interfaces/cli/backtest_cli.py`:
  - Thêm CLI flags `--report-period` (nhận `monthly`/`quarterly`/`full` cùng mọi alias hợp lệ `month/m`, `quarter/q`, `all/none` qua `normalize_period_mode`) và `--report-style {table,detailed}`.
  - Chuẩn hóa thứ tự ưu tiên tuyệt đối: CLI flag (`--report-period`/`--report-style`) > `reporting.params` (bao gồm `--set-report-param`) > `reporting` config (`ReportConfig`) > mặc định (`monthly` / `table`).
  - Truyền `period_mode` đã chuẩn hóa vào `report_params["period_mode"]` trong `build_reports(...)` và `save_backtest_visualizations(..., period_mode=period_mode)` trong `persist_outputs(...)`.
  - Ở `portfolio` mode (`_portfolio_payload`), truyền `portfolio_leg_results=response.legs` và `portfolio_attribution_data=getattr(response, "attribution_data", None)` vào `ReportContext.extras` để kích hoạt Mức 2 `exact_drifted_weight`.
  - Lưu `*_periods_<mode>.csv` (`payload["artifacts"]["periodic_csv"]`) và với portfolio có `leg_periods` lưu thêm `*_periods_<mode>_legs.csv` (`payload["artifacts"]["periodic_legs_csv"]`) khi `output.save_trades_csv=True` và `save_periodic_csv=True` (mặc định). Ghi CSV trước khi ghi `*_summary.json` và `README.md` để cả JSON, README và Terminal đều có sẵn đường dẫn artifact đầy đủ.
  - Sanitize non-finite float (`NaN`/`Inf`/`-Inf` và numpy scalar tương ứng $\rightarrow$ `None`) trên bản sao khi xuất JSON với `allow_nan=False` cho `*_summary.json` (không mutate `payload` trong bộ nhớ, bảo toàn 100% tương thích ngược).
  - Khi `period_mode == "full"`, `_build_backtest_readme` giữ nguyên 100% bố cục `README.md` cũ; `run_cli()` in bảng báo cáo cho `single`, `portfolio`, `paper` (không chạm `live`).

## 2. Danh Sách File Đã Tạo / Sửa
- `quantsystem/interfaces/cli/report_formatter.py` (`New`): Formatter Terminal (table/detailed), README.md Mức 1, DataFrame CSV Mức 1 (có dòng `TOTAL`) & Mức 2 (`leg_periods`).
- `quantsystem/interfaces/cli/backtest_cli.py` (`Modified`): CLI flags `--report-period`/`--report-style`, precedence resolution, portfolio extras wiring, periodic CSV export, strict JSON (`allow_nan=False`), README & visualization wiring, terminal output.

## 3. Public Contracts & Signatures Cho Stage T

### 3.1 `quantsystem/interfaces/cli/report_formatter.py`
- `normalize_period_display_style(value: Optional[str], default: str = "table") -> str`
- `format_periodic_console_report(payload: Dict[str, Any], style: str = "table") -> str`
- `build_periodic_readme(payload: Dict[str, Any]) -> str`
- `periodic_rows_to_dataframe(periodic_report: Optional[Dict[str, Any]]) -> pd.DataFrame`
- `leg_periodic_rows_to_dataframe(periodic_report: Optional[Dict[str, Any]]) -> pd.DataFrame`
- Constants: `BASE_PERIOD_COLUMNS`, `LEG_PERIOD_COLUMNS`

### 3.2 `quantsystem/interfaces/cli/backtest_cli.py`
- CLI flags: `--report-period {monthly,quarterly,full}` (supports aliases via `normalize_period_mode`), `--report-style {table,detailed}`.
- Helpers:
  - `_resolve_report_period_mode(config: RuntimeConfig) -> str`
  - `_resolve_report_display_style(config: RuntimeConfig) -> str`
  - `_sanitize_for_json(value: Any) -> Any`
- Artifact keys in `payload["artifacts"]`:
  - `"periodic_csv"`: `<out_dir>/<run_slug>_periods_<mode>.csv`
  - `"periodic_legs_csv"`: `<out_dir>/<run_slug>_periods_<mode>_legs.csv` *(portfolio với `leg_periods` không rỗng)*
- `payload["run"]["report"]`: bổ sung `"period_mode"` và `"period_display_style"` bên cạnh `"name"` và `"params"`.

## 4. Kết Quả Kiểm Chứng (Exit Gate)
- `compileall`: `PASS` (`main.py quantsystem tests`, exit code 0).
- `unittest`: `60/60 PASS` (`4.267s`, 0 regression).
- CLI `--help` smoke test: `PASS` — hiển thị rõ `--report-period {monthly,quarterly,full}` và `--report-style {table,detailed}`.
- Smoke check Stage 3: `PASS` — xác minh precedence override (`CLI > params > config > default`), `format_periodic_console_report` (`table`/`detailed`, `INF`/`n/a`, thứ tự kỳ trước Full Summary, portfolio giữ Mức 1), `build_periodic_readme` (periodic + legacy fallback cho `full`), `periodic_rows_to_dataframe` (dòng cuối `TOTAL`), `leg_periodic_rows_to_dataframe` (sort đúng chuẩn), `persist_outputs` strict JSON (`allow_nan=False`) không mutate in-memory payload.

## 5. Lưu Ý Cho Stage T (Test & Verify)
- Toàn bộ 3 lát cắt Code (Stage 1, 2, 3) đã hoàn thành; Stage T tạo `tests/test_periodic_reporting.py` phủ đủ 6 nhóm theo Spec §7.1:
  1. Compounding & Accounting Conservation (`monthly` & `quarterly`, sai số `< 1e-6`).
  2. Cross-Boundary Trade Attribution (`opened_trades`, `carried_open_trades`, `total_trades`, `realized_pnl`, `unrealized_pnl_delta`).
  3. Portfolio Level-2 Attribution Conservation (`exact_drifted_weight` sai số `< 1e-6`, fallback `target_weight_estimate` & `unavailable`, CSV `*_periods_<mode>_legs.csv`, Terminal/`README.md` giữ gọn Mức 1).
  4. Edge Cases (0 trades, 100% win `profit_factor_infinite`/`"INF"`, flat equity, short partial period `< 5` bars $\rightarrow$ `sharpe_ratio is None`/`"n/a"`, bankruptcy `equity <= 0`, tz-naive/UTC mixed, strict JSON `allow_nan=False`).
  5. Config/CLI/README/CSV/Visualization integration (precedence, thứ tự in kỳ trước Full Summary, dòng `TOTAL` cuối CSV, dashboard vẽ Quarterly & không mất kỳ 1).
  6. Regression: 100% `unittest discover` PASS + thực nghiệm CLI trên dữ liệu thật (`single` & `portfolio`, `monthly`/`quarterly`/`full`) ghi vào thư mục tạm hoặc dọn sạch sau khi kiểm tra.
