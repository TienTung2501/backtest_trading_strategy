# Handoff — Targeted Fix 1 (Stage T Bug: `end_of_backtest` Ledger Conservation)

> Trạng thái: **`PASS`** — Đã sửa tận gốc lỗi bảo toàn sổ cái tại `BacktestEngine` và vượt qua 100% Exit Gate (`80/80 PASS`).

## 1. Nguyên Nhân Gốc Rễ
- Trong `quantsystem/domain/services/backtest_engine.py`:
  - Tại vòng lặp bar cuối (dòng 150), `_record_equity_close(ts, close)` ghi `self.equity_history[-1]["equity"] = self._current_equity(last_close)` **trước** khi đóng cưỡng bức các vị thế còn mở.
  - Ngay sau vòng lặp (dòng 158–171), `_close_all_positions(..., reason="end_of_backtest")` trừ `commission + slippage` thoát lệnh vào `self.capital`, nhưng **không cập nhật lại** `self.equity`, `self._hwm` và bản ghi cuối `self.equity_history[-1]`.
  - `_build_result` trả `final_capital = self.capital` trong khi `equity_curve.iloc[-1]` vẫn mang giá trị trước trừ phí tất toán, gây sai lệch bảo toàn sổ cái (`equity_curve.iloc[-1] != final_capital`) và làm `Reconciliation: FAIL` trên mọi lượt chạy có vị thế mở đến bar cuối.

## 2. Thay Đổi Đã Thực Hiện (Phương Án 1 — Sửa Tận Gốc Sổ Cái)
- **`quantsystem/domain/services/backtest_engine.py`** (`Modified`):
  - Thêm phương thức `_sync_terminal_equity_record(self, mark_price: float) -> None` và gọi ngay sau `self._close_all_positions(..., reason="end_of_backtest")` trong `BacktestEngine.run()`.
  - Đồng bộ trạng thái sổ cái sau tất toán:
    - Tính `eq = self._current_equity(mark_price)` (khớp tuyệt đối `self.capital` khi `self.positions` rỗng) và cập nhật `self.equity = eq`.
    - Khi `self.equity_history` không rỗng: lấy đỉnh trước bar cuối `prior_hwm = self.equity_history[-2]["high_water_mark"]` (nếu `len >= 2`) hoặc `self.config.initial_capital` (nếu `len == 1`), tránh dùng đỉnh tạm trước khi trừ phí của chính bar cuối.
    - Cập nhật nhất quán `self._hwm = max(prior_hwm, eq)` và `dd = (eq - self._hwm) / self._hwm if self._hwm > 0.0 else 0.0` (bảo vệ chia 0).
    - Cập nhật `self.equity_history[-1]` với đầy đủ các trường `equity`, `capital`, `drawdown`, `high_water_mark`, `open_positions`.
  - Đã kiểm tra `_build_result` và toàn bộ luồng sau dòng 171: chỉ đọc `self.equity_history` (`equity_curve`, `drawdown_curve`) và `self.capital` (`final_capital`) — nay đồng nhất tuyệt đối.
  - Không thay đổi logic tín hiệu, vào/thoát lệnh, chi phí/slippage, hay sửa `tests/test_periodic_reporting.py`.
- **`docs/plans/20261130_periodic-backtest-reporting/progress.md`** (`Modified`):
  - Ghi nhận 1 dòng vào Decision Log cho `[Targeted Fix 1]`.

## 3. Kết Quả Exit Gate
- **`compileall`** (`.\.venv\Scripts\python.exe -m compileall -q main.py quantsystem tests`): **`PASS`** (exit code 0).
- **`unittest discover`** (`.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v`): **`80/80 PASS`** (`10.882s`):
  - 60/60 unit test cũ: **PASS** (0 regression).
  - 20/20 unit test mới trong `tests/test_periodic_reporting.py`: **PASS**, bao gồm `test_end_of_backtest_forced_close_reconciliation_conservation` (`frequency='M'` và `'Q'`).

## 4. Bước Tiếp Theo
- Bàn giao lại Agent Chủ để chạy tái xác minh Stage T (CLI smoke test 6 kịch bản dữ liệu thực + chuyển Stage T sang `DONE`).
