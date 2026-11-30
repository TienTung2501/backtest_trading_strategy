# Master Plan: Chiến Lược EMA Pivot Pullback (`ema_pivot_pullback`)

- **Task Slug**: `20261129_ema-pivot-pullback`
- **Spec / Nguồn yêu cầu**: `docs/specs/ema_pivot_pullback_spec.md` (Draft v1.0, dựa trên Pine Script v5 `"EMA & Trend Pro"` + yêu cầu Pullback Price Action R:R = 3.5)
- **Mục tiêu**: Triển khai hoàn chỉnh chiến lược `EmaPivotPullback` vào `QuantSystem` kèm cơ chế **Signal Funnel Diagnostics & Setup Audit Metadata** để vừa chạy backtest định lượng 100% tự động, vừa xuất dữ liệu lọc nhiễu phục vụ kiểm chứng thủ công (human verification).
- **Ràng buộc cốt lõi**:
  - Tuân thủ nghiêm Clean Architecture (`interfaces -> application -> domain`, `infrastructure -> application -> domain`).
  - Bảo toàn 100% tương thích ngược với config (`run.yaml`), strategy, report và bộ test hiện có.
  - Đảm bảo **Zero Look-Ahead Bias** (đặc biệt với `pivothigh/pivotlow(5, 5)` chỉ xác nhận tại bar `t = p + 5`) và xử lý an toàn edge cases (`NaN`, chia cho 0, `range == 0`, UTC).
  - Không chạm vùng cấm trong `GEMINI.md` (`storage/candles/`, `.env*`, `live_execution.py`, `quantsystem/strategy/legacy/`, `run.yaml`).

---

## 1. Architecture Mapping & Gap Analysis

| Mục yêu cầu | Layer / File hiện có | Trạng thái (`Reuse` / `Extend` / `New`) | Thay đổi dự kiến |
| :--- | :--- | :---: | :--- |
| Chuẩn hóa dữ liệu OHLCV, khớp lệnh `next_bar_open`, SL trước TP, Gap Protection, `max_positions` | `quantsystem/domain/services/backtest_engine.py` | `Reuse` + `Extend` | Tái sử dụng toàn bộ execution loop; bổ sung truyền `signal.metadata` vào `TradeRecord` và thu thập `strategy.get_diagnostics()` vào `BacktestResult`. |
| Mô hình tín hiệu (`Signal`, `SignalType`, `metadata`) | `quantsystem/domain/entities/signal.py` | `Reuse` | Đã có sẵn `stop_loss`, `take_profit`, `reason`, `metadata: Dict[str, Any]`. Không cần sửa. |
| Lưu Setup Audit Metadata theo từng lệnh | `quantsystem/domain/entities/trade.py` | `Extend` | Thêm trường tùy chọn `metadata: Dict[str, Any] = field(default_factory=dict)` trên `TradeRecord`; chỉ serialize `"metadata"` trong `to_dict()` khi không rỗng để giữ tương thích schema cũ. |
| Trả về Phễu lọc (`Signal Funnel`) sau khi chạy backtest | `quantsystem/domain/services/backtest_result.py` | `Extend` | Thêm trường tùy chọn `strategy_diagnostics: Dict[str, Any] = field(default_factory=dict)` trên `BacktestResult`. |
| Giao diện chiến lược 1 tầng | `quantsystem/strategy/base.py` | `Reuse` | Kế thừa `BaseStrategy` (`calculate_indicators`, `generate_signals`, `_init_strategy`). |
| Chỉ báo nhân quả & hàm Price Action thuần toán | `quantsystem/strategy/builtin/_ema_pivot_pullback_helpers.py` | `New` | Module helper thuần (pure functions): EMA chuẩn TradingView, Wilder ATR(14), Causal Pivot High/Low(5,5), Line-Body Constraint, Pinbar, Engulfing, SL/TP 3.5R. |
| Chiến lược EMA Pivot Pullback & Máy trạng thái 4 trạng thái | `quantsystem/strategy/builtin/ema_pivot_pullback.py` | `New` | Class `EmaPivotPullback(BaseStrategy)` với Structure-Based Lifecycle (`IDLE`/`ARMED`/`WAITING_PULLBACK`/`CONSUMED`), `on_signal_rejected`, `get_diagnostics`, Near-Miss Audit. |
| Đăng ký chiến lược & export | `quantsystem/strategy/builtin/__init__.py`, `quantsystem/strategy/registry.py` | `Extend` | Export `EmaPivotPullback` và đăng ký canonical name `"ema_pivot_pullback"` (aliases: `"pivot_pullback"`, `"ema_pullback"`, `source="builtin"`). |
| Xuất `strategy_diagnostics` ra CLI / JSON output | `quantsystem/interfaces/cli/backtest_cli.py` | `Extend` | Trong `_single_payload()` (chỉ khi `result.strategy_diagnostics` không rỗng), bổ sung trường `"strategy_diagnostics"` vào payload lưu ra `results/` mà không ảnh hưởng chiến lược khác. |
| Kiểm thử nghiệm thu & chạy thực nghiệm | `tests/test_ema_pivot_pullback_strategy.py` | `New` | 6 nhóm unit test theo Spec Mục 10 + chạy thử CLI/script đo Signal Funnel trên dữ liệu thực sẵn có trong `storage/candles/`. |

---

## 2. Xung Đột Tiềm Ẩn & Quyết Định Thiết Kế

1. **Ghi đè `active_level` trong Pine Script gốc khi đang chờ Pullback**:
   - *Vấn đề*: Script Pine gốc dùng chung 1 biến `active_level`, nên khi giá phá đỉnh cũ rồi tạo đỉnh mới sau 5 nến trước khi hồi về, đường đỉnh cũ bị ghi đè mất.
   - *Phương án chốt*: Tách thành 2 biến độc lập `candidate_level` (theo dõi pivot mới như Pine gốc) và `broken_level` (khóa mức vừa phá để chờ pullback; chỉ **Rollover** khi `candidate_level` mới cũng bị phá vỡ).
2. **Bảo toàn schema cũ của `TradeRecord.to_dict()` và `BacktestResult`**:
   - *Vấn đề*: Các test/report hiện có (`test_modular_reporting.py`, `strategy_run_standard.py`) đang đọc `TradeRecord.to_dict()` và `BacktestResult`.
   - *Phương án chốt*: Cả `TradeRecord.metadata` và `BacktestResult.strategy_diagnostics` đều có default `field(default_factory=dict)` và chỉ bổ sung key vào output khi non-empty, đảm bảo 0% breaking change.
3. **Ngữ nghĩa `ta.pivothigh(high, 5, 5)` chống tie/flat-top & zero look-ahead**:
   - *Vấn đề*: `BreakoutRetest._pivot_high` hiện có dùng `shifted == rolling_max`, có thể bắn nhiều pivot liên tiếp khi 2 nến liền kề có `high` bằng nhau.
   - *Phương án chốt*: Trong `_ema_pivot_pullback_helpers.py`, triển khai pivot nhân quả bám sát TradingView (`high[p] > high[p-left..p-1]` và `high[p] >= high[p+1..p+right]` — hoặc strict 2 phía, ghi nhận tại bar xác nhận `t = p + right`).
4. **Hành vi `on_signal_rejected` với quy tắc One-Shot per Breakout**:
   - *Vấn đề*: Khi `BacktestEngine` từ chối lệnh (do `gap_protection` hoặc `max_positions`), strategy cần biết để không làm lệch thống kê phễu.
   - *Phương án chốt*: Ghi nhận vào `diagnostics["signals_rejected_by_engine"]` (phân tách theo lý do), mặc định giữ trạng thái `CONSUMED` cho `gap_protection` (vì nến tín hiệu đã bị gap phá SL), và hỗ trợ tùy chọn cấu hình nếu cần hoàn quota.
5. **Hai điểm mở nhỏ trong Spec cần xác nhận nhẹ trước/trong Stage 1–2**:
   - `sl_mode` mặc định `"candle_extreme"` (đặt SL ngay `Low_t` / `High_t`) và hỗ trợ `"full_candle_range"` (`Close_t ± (High_t - Low_t)`).
   - `engulfing_touch_scope` mặc định `"signal_bar"` (chặt trên cây nến `t`) và hỗ trợ `"pattern_pair"` (râu cụm 2 nến `t-1..t`) để so sánh tần suất ở Stage T.

---

## 3. Phân Rã Theo Stage (Mỗi Stage = 1 Phiên Chat)

### Stage 1: Domain Diagnostics Plumbing & Pure Helpers *(Code Slice 1)*
- **Mục tiêu**: Mở rộng nhẹ Domain (`TradeRecord`, `BacktestResult`, `BacktestEngine`) để truyền metadata & diagnostics không phá vỡ tương thích ngược, đồng thời xây dựng module tính toán thuần `_ema_pivot_pullback_helpers.py`.
- **Files in Scope** *(4 file)*:
  - `quantsystem/domain/entities/trade.py`
  - `quantsystem/domain/services/backtest_result.py`
  - `quantsystem/domain/services/backtest_engine.py`
  - `quantsystem/strategy/builtin/_ema_pivot_pullback_helpers.py` *(New)*
- **Public Contracts / Interfaces tạo ra**:
  - `TradeRecord.metadata: Dict[str, Any]`
  - `BacktestResult.strategy_diagnostics: Dict[str, Any]`
  - `_ema_pivot_pullback_helpers`:
    - `compute_ema(close: pd.Series, span: int) -> pd.Series`
    - `compute_wilder_atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series`
    - `compute_causal_pivot_high(high: pd.Series, left: int = 5, right: int = 5) -> pd.Series`
    - `compute_causal_pivot_low(low: pd.Series, left: int = 5, right: int = 5) -> pd.Series`
    - `evaluate_line_body_constraint(...) -> LineBodyCheckResult`
    - `detect_pinbar(...) -> bool`
    - `detect_engulfing(...) -> bool`
    - `compute_sl_tp(...) -> Optional[Tuple[float, float, float]]`
- **Exit Gate**: `compileall` pass + toàn bộ unit test hiện có (`unittest discover`) pass không regression + ghi `handoff_stage_01.md` + cập nhật `progress.md`.

### Stage 2: Strategy Core, Registry & CLI Output *(Code Slice 2)*
- **Mục tiêu**: Xây dựng lớp chiến lược `EmaPivotPullback(BaseStrategy)` đầy đủ State Machine + Phễu lọc Diagnostics + Near-Miss Audit, đăng ký vào `StrategyRegistry`, và nối đầu ra `strategy_diagnostics` vào CLI single-run payload.
- **Files in Scope** *(4 file)*:
  - `quantsystem/strategy/builtin/ema_pivot_pullback.py` *(New)*
  - `quantsystem/strategy/builtin/__init__.py`
  - `quantsystem/strategy/registry.py`
  - `quantsystem/interfaces/cli/backtest_cli.py`
- **Phụ thuộc đầu vào**: `handoff_stage_01.md`
- **Public Contracts / Interfaces tạo ra**:
  - `EmaPivotPullback(BaseStrategy)` với `default_params` khớp Spec Mục 8, `calculate_indicators()`, `generate_signals()`, `on_signal_rejected()`, `get_diagnostics() -> Dict[str, Any]`.
  - Canonical strategy name `"ema_pivot_pullback"` (aliases `"pivot_pullback"`, `"ema_pullback"`).
- **Exit Gate**: `compileall` pass + toàn bộ unit test hiện có pass + `python main.py --list-strategies` liệt kê `ema_pivot_pullback` + ghi `handoff_stage_02.md` + cập nhật `progress.md`.

### Stage T: Verification, Acceptance Tests & Baseline Experiment *(Phiên Test riêng)*
- **Mục tiêu**: Viết trọn bộ unit test nghiệm thu 6 nhóm theo Spec Mục 10, chạy full test suite, và thực thi chạy thử thực nghiệm trên dữ liệu thực có sẵn (VD: `BTCUSD`, `ETHUSD`) để xuất bảng **Signal Funnel & so sánh cấu hình** (`invalidation_mode`, `engulfing_touch_scope`, `sl_mode`) phục vụ đánh giá máy 100%.
- **Files in Scope**:
  - `tests/test_ema_pivot_pullback_strategy.py` *(New)*
- **Acceptance Criteria**:
  1. Zero Look-Ahead & Pivot Causality Test pass (sửa bar `> t` không đổi pivot/signal tại `<= t`).
  2. Pine Script Parity Test pass (`trend_state`, `pivot(5,5)`, reset khi cross, `use_wick_break` True/False).
  3. Structure Rollover & Invalidation Test pass (pivot mới chưa phá không xóa `broken_level`; test đủ 3 mode invalidation).
  4. Line-Body Constraint Boundary Test pass cho cả Long & Short.
  5. Price Action (Pinbar + Engulfing) & SL/TP 3.5R + `BacktestEngine` SL-before-TP & Gap Protection Test pass.
  6. Diagnostics Funnel Consistency & `TradeRecord.metadata` Test pass.
  7. Chạy thực nghiệm thực tế không chạm `run.yaml`, báo cáo số liệu Signal Funnel + phân phối `bars_since_breakout`.
- **Exit Gate**: Toàn bộ `unittest discover` pass 100% + bảng kết quả thực nghiệm trong `handoff_stage_test.md` + cập nhật `progress.md`.

### Stage D: Architecture Review & Documentation *(Phiên Tài liệu riêng)*
- **Mục tiêu**: Review toàn diện tuân thủ Clean Architecture, look-ahead safety, edge cases, type hints; cập nhật trạng thái Spec và tài liệu hướng dẫn chạy + đọc Signal Funnel / Audit Log để verify bằng mắt.
- **Files in Scope**:
  - `docs/specs/ema_pivot_pullback_spec.md`
  - `docs/muc_luc_tai_lieu_20260406.md` *(nếu cần bổ sung mục lục)*
- **Exit Gate**: Checklist review đạt `READY TO COMMIT` + `handoff_stage_docs.md` + đánh dấu `DONE` toàn bộ `progress.md`.
