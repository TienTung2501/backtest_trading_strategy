# Handoff — Stage T: Verification, Acceptance Tests & Real-Data CLI Smoke Test

> Trạng thái: **`PASS`** *(Re-Verify sau Targeted Fix 1 — `compileall` PASS, `80/80` unit tests PASS, `6/6` real-data CLI smoke tests PASS)*.

## 1. Phạm Vi Đã Thực Hiện & Tái Kiểm Chứng
- Bộ kiểm thử nghiệm thu `tests/test_periodic_reporting.py` (`20` test methods phủ đủ 6 nhóm Spec §7.1):
  1. **Compounding & Accounting Conservation**: `monthly`/`quarterly` 15 tháng, neo drawdown mở kỳ, `build_periodic_summary("Q")`, và bảo toàn sổ cái khi đóng lệnh `end_of_backtest`.
  2. **Cross-Boundary Trade Attribution**: lệnh mở T1 giữ qua T2 đóng T3 + lệnh đang mở (`opened_trades`, `carried_open_trades`, `total_trades`, `realized_pnl`, `unrealized_pnl_delta`).
  3. **Portfolio Level-2 Attribution**: 3 leg lịch giao dịch khác nhau 24/7 vs business-day + `rebalance_cost_bps=20` (`exact_drifted_weight` sai số `< 1e-6`, đủ 2 nhánh fallback `target_weight_estimate` & `unavailable`, xuất `*_periods_<mode>_legs.csv`, Terminal & `README.md` giữ gọn Mức 1).
  4. **Edge Cases**: 0 trades vẫn phản ánh MTM equity/DD, 100% win (`profit_factor=None`/`profit_factor_infinite=True`/`"INF"`), flat equity & short partial `< 5` bars (`sharpe_ratio=None`/`"n/a"`), bankruptcy (`equity <= 0`), empty equity curve, mixed tz-naive & offset `+07:00` về UTC, strict JSON `allow_nan=False`.
  5. **Config / CLI / README / CSV / Visualization Integration**: default `monthly`/`table`, aliases & fail-fast `ValueError`, precedence `CLI > params > config > default`, thứ tự in kỳ trước `FULL BACKTEST CONSOLIDATED SUMMARY` ở cả `table`/`detailed` & `README.md`, dòng `TOTAL` cuối CSV, dashboard `monthly`/`quarterly` chuyển title & không mất kỳ đầu tiên.
  6. **Backward Compatibility**: `period_mode="full"` cho cả `single` & `portfolio` không thêm `periodic_report`, giữ 100% key & bố cục `README.md` legacy.
- Không sửa mã nguồn sản xuất (`quantsystem/`), `run.yaml`, `run_portfolio_trendfollowing_research.yaml`, `storage/candles/`. Thư mục tạm thực nghiệm ngoài repo đã được dọn sạch tự động (`TemporaryDirectory`).

## 2. Kết Quả Exit Gate (Re-Verify)
- **`compileall`** (`.\.venv\Scripts\python.exe -m compileall -q main.py quantsystem tests`): **`PASS`** (exit code 0).
- **`unittest discover -s tests -p "test_*.py" -v`**: **`80/80 PASS`** (`10.947s`):
  - **60/60 test cũ**: **100% PASS** (0 regression).
  - **20/20 test mới** trong `tests/test_periodic_reporting.py`: **100% PASS**, bao gồm `test_end_of_backtest_forced_close_reconciliation_conservation` (`frequency='M'` và `'Q'`).

## 3. Bảng Kết Quả Thực Nghiệm CLI Trên Dữ Liệu Thực (6/6 PASS)
*(Chạy qua bản sao YAML tạm chỉ trỏ `output.results_dir` ra thư mục tạm ngoài repo, giữ nguyên 100% tham số nghiên cứu & dữ liệu thực từ `run.yaml` và `run_portfolio_trendfollowing_research.yaml`)*

| Kịch bản CLI | Mode / Period / Style | Exit | Time | Periods (Legs) | Strict JSON | Recon Passed | `equity_diff` / `return_diff` | `trades_diff` / `dd_diff` | `leg_recon` (`max_leg_diff`) | Artifacts (Order / L1 / CSV / Dash) | Kết luận |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- | :---: |
| `run.yaml --report-period monthly` | single / monthly / table | 0 | 7.93s | 43 (—) | PASS | **`True`** | `0.0` / `6.94e-17` | `0` / `0.0` | N/A | Stdout+README OK / CSV+TOTAL / PNG OK | **PASS** |
| `run.yaml --report-period quarterly` | single / quarterly / table | 0 | 7.95s | 15 (—) | PASS | **`True`** | `0.0` / `3.75e-16` | `0` / `0.0` | N/A | Stdout+README OK / CSV+TOTAL / PNG OK | **PASS** |
| `run.yaml --report-period quarterly --report-style detailed` | single / quarterly / detailed | 0 | 7.56s | 15 (—) | PASS | **`True`** | `0.0` / `3.75e-16` | `0` / `0.0` | N/A | Stdout+README OK / CSV+TOTAL / PNG OK | **PASS** |
| `run.yaml --report-period full` | single / full / table | 0 | 8.13s | 0 (—) | PASS | N/A | N/A | N/A | N/A | Legacy README (50L) / No period CSV / PNG OK | **PASS** |
| `run_portfolio_...yaml --mode portfolio --report-period monthly` | portfolio / monthly / table | 0 | 19.62s | 231 (1386) | PASS | **`True`** | `0.0` / `4.58e-16` | `0` / `0.0` | **`True`** (`1.64e-10`) | Stdout+README L1 gọn (293L) / L1+L2 CSV / PNG OK | **PASS** |
| `run_portfolio_...yaml --mode portfolio --report-period quarterly` | portfolio / quarterly / table | 0 | 9.66s | 77 (462) | PASS | **`True`** | `0.0` / `4.30e-16` | `0` / `0.0` | **`True`** (`1.80e-10`) | Stdout+README L1 gọn (139L) / L1+L2 CSV / PNG OK | **PASS** |

*Chi tiết bổ sung đã xác minh cho cả 6 kịch bản:*
- `*_summary.json`: vượt qua strict JSON (`parse_constant` chặn `NaN`/`Infinity` + `json.dumps(..., allow_nan=False)`).
- Thứ tự hiển thị trên stdout và `README.md` (với `monthly`/`quarterly`): bảng/block từng kỳ nằm hoàn toàn **trước** `FULL BACKTEST CONSOLIDATED SUMMARY` kèm `Reconciliation: PASS`.
- `realized_pnl_diff`: `0.0` (single monthly, portfolio monthly/quarterly) và `1.82e-12` (single quarterly) — đều `< 1e-6`.
- Portfolio Mức 2: `leg_attribution_method == "exact_drifted_weight"`, xuất đầy đủ `*_periods_<mode>_legs.csv` khớp số dòng JSON (`1386` / `462`), trong khi Terminal & `README.md` giữ gọn Mức 1.

## 4. Lịch Sử Phát Hiện & Khắc Phục Bug (Targeted Fix 1)
- **Phát hiện ban đầu (Stage T lần 1)**: `single` mode gặp `Reconciliation: FAIL` trên `run.yaml` (`equity_diff = $31.598371`, `return_diff = 3.16e-4`) do `BacktestEngine._close_all_positions(..., reason="end_of_backtest")` trừ phí thoát lệnh vào `self.capital` sau vòng lặp nhưng chưa đồng bộ lại `self.equity_history[-1]`.
- **Khắc phục (`handoff_stage_fix_01.md`)**: `stage-coder` bổ sung `_sync_terminal_equity_record()` trong `quantsystem/domain/services/backtest_engine.py` ngay sau tất toán `end_of_backtest` để đồng bộ `self.equity`, `self._hwm` (tính từ đỉnh trước bar cuối) và `self.equity_history[-1]` (`equity`, `capital`, `high_water_mark`, `drawdown`, `open_positions`) khớp tuyệt đối `final_capital`.
- **Kết quả tái kiểm chứng**: Toàn bộ 3 kịch bản `single` theo kỳ giảm `equity_diff` từ `$31.598371` xuống **`0.0`** (`return_diff <= 3.75e-16`), `80/80` unit tests và `6/6` kịch bản CLI thực nghiệm đạt **`PASS`**.

## 5. Khuyến Nghị Bàn Giao Sang Stage D
- Stage T hoàn tất (`DONE`). Sẵn sàng chuyển sang **Stage D (Architecture Review & Documentation)**: review tuân thủ Clean Architecture / Financial Integrity / backward compatibility và cập nhật trạng thái Spec (`docs/specs/periodic_backtest_reporting_spec.md`) cùng tài liệu liên quan.
