# Handoff — Stage D: Final Polish, Architecture Review & Documentation

> Trạng thái: **`DONE` / `READY_TO_COMMIT`** *(2026-11-30 — `compileall` PASS, `80/80` unit tests PASS, tài liệu & Spec đã đồng bộ đầy đủ)*.

## 1. Checklist Review Độc Lập (`READY_TO_COMMIT`)

| Hạng mục kiểm duyệt | Kết quả | Ghi chú xác minh |
| :--- | :---: | :--- |
| **Clean Architecture** (`interfaces -> application -> domain`, `reporting -> domain`) | **PASS** | Giữ nguyên hệ reporting 1 tầng; tách `report_formatter.py` khỏi `backtest_cli.py`, không tạo vòng phụ thuộc giữa các tầng. |
| **Numerical & Financial Integrity** | **PASS** | Carry-over `start_equity`, neo drawdown mở kỳ, đồng bộ sổ cái cuối kỳ `_sync_terminal_equity_record()`, bảo toàn compounding/equity/trades/DD & strict JSON (`allow_nan=False`). |
| **Portfolio Level-2 Attribution** | **PASS** | `exact_drifted_weight` khớp từng kỳ `< 1e-6` (`max_leg_diff <= 1.80e-10` trên dữ liệu thực), có đủ 2 nhánh fallback `target_weight_estimate` & `unavailable`, Terminal/`README.md` giữ gọn Mức 1. |
| **Backward Compatibility** | **PASS** | 60/60 unit test cũ PASS 100%; `period_mode="full"` giữ nguyên schema JSON và bố cục `README.md` legacy. |
| **Vùng cấm (`GEMINI.md` §5)** | **PASS** | Không chạm `storage/candles/`, `.env*`, `live_execution.py`, `quantsystem/strategy/legacy/`, `run.yaml`, `run_portfolio_trendfollowing_research.yaml`. |
| **Type Hints & Edge Cases** | **PASS** | Đã xử lý đầy đủ ca biên (0 trades, 100% win, flat equity, short partial period, bankruptcy, empty series, tz-naive/UTC mixed). |

## 2. Các Điểm Polish Nhỏ Đã Hoàn Thiện Từ Review
1. **`quantsystem/domain/services/reporting.py`**:
   - `_resolve_global_drawdown_series()`: bổ sung tham số `initial_capital: float = 0.0`; khi `drawdown_curve=None` (nhánh fallback), neo `peak = np.maximum(peak, float(initial_capital))` nếu `initial_capital > 0` để đồng bộ với `period_max_drawdown` kỳ 1 khi bar 0 giảm dưới vốn gốc.
   - Dọn dead code: gỡ biến thừa `period_key_array` / `_ = period_key_array` và hàm không có caller `_normalize_resample_frequency()`.
2. **`quantsystem/reporting/visualization.py`**:
   - `_periodic_returns()`: chuyển `pd.to_datetime(clean_eq.index, utc=True)` (kèm lọc `NaT`) lên **trước** `.sort_index(kind="mergesort")` để tránh `TypeError` khi nhận object index trộn lẫn timestamp tz-naive và tz-aware.

## 3. Tài Liệu Đã Cập Nhật
1. **`docs/specs/periodic_backtest_reporting_spec.md`**:
   - Chuyển trạng thái từ `Approved v1.1` sang **`Implemented (2026-11-30)`**, cập nhật phạm vi gồm `interfaces/cli/report_formatter.py` và `domain/services/backtest_engine.py`.
   - Bổ sung Mục `7.3`: ghi nhận tách `report_formatter.py`, đồng bộ sổ cái `_sync_terminal_equity_record()` và tóm tắt kết quả nghiệm thu (`80/80` unit tests + `6/6` real-data CLI smoke tests PASS).
2. **`docs/muc_luc_tai_lieu_20260406.md`**:
   - Bổ sung liên kết `docs/specs/periodic_backtest_reporting_spec.md` tại Mục 2 (`Tài liệu chuyên đề`).
3. **`docs/huong_dan_su_dung_toan_bo_tinh_nang_20260406.md`**:
   - Bổ sung hướng dẫn `--report-period monthly|quarterly|full`, `--report-style table|detailed`, YAML `reporting.period_mode` / `period_display_style`, quy ước mặc định `monthly -> Full Backtest Consolidated Summary`, các file CSV `*_periods_<mode>.csv` & `*_periods_<mode>_legs.csv`, và cơ chế tự chuyển panel Dashboard Monthly/Quarterly.
4. **`docs/modular_reporting_implementation_report_20260406.md`**:
   - Bổ sung Mục 9 ghi nhận nâng cấp Periodic Backtest Reporting (Monthly/Quarterly, Portfolio 2 tầng, Dashboard panel switching, `report_formatter.py`, và `_sync_terminal_equity_record()`).

## 4. Kết Quả Exit Gate Cuối Cùng
- **`compileall`** (`.\.venv\Scripts\python.exe -m compileall -q main.py quantsystem tests`): **`PASS`** (exit code 0).
- **`unittest discover`** (`.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v`): **`80/80 PASS`** (`14.177s`, 0 failures, 0 errors).
- **Targeted Polish Verification**: Xác minh trực tiếp cả 2 case mới (`_resolve_global_drawdown_series` neo `initial_capital` khi `drawdown_curve=None` khớp `-0.10`, và `_periodic_returns` xử lý an toàn object index trộn tz-naive & tz-aware) — **`EDGE_CHECKS_OK`**.
- **Trạng thái Master Plan**: Đã đóng toàn bộ `docs/plans/20261130_periodic-backtest-reporting/progress.md` sang **`DONE`**.
