# Handoff — Stage 02: Strategy Core, Registry & CLI Output

> File gọn ≤ 150 dòng làm đầu vào trực tiếp cho phiên Stage T (Acceptance Tests & Baseline Experiment).

## 1. Tóm Tắt Đã Hoàn Thành
- Triển khai đầy đủ chiến lược `EmaPivotPullback(BaseStrategy)` với máy trạng thái 4 trạng thái (`IDLE` / `ARMED` / `WAITING_PULLBACK` / `CONSUMED`), tách độc lập `candidate_level` và `broken_level`, hỗ trợ Structure Rollover, Structure-Based Invalidation (đủ các mode theo Spec + alias), `max_pullback_bars`, Line-Body Constraint (`signal_bar` và `pattern_pair`), Pinbar & Engulfing, SL/TP cố định 3.5R, One-Shot per Breakout, `on_signal_rejected` và `get_diagnostics()`.
- Đăng ký canonical name `"ema_pivot_pullback"` (aliases: `"pivot_pullback"`, `"ema_pullback"`, `source="builtin"`) trong `StrategyRegistry` và export từ `quantsystem/strategy/builtin/__init__.py`.
- Nối `result.strategy_diagnostics` vào `_single_payload()` trong `quantsystem/interfaces/cli/backtest_cli.py` (chỉ chèn key `"strategy_diagnostics"` khi dict không rỗng, giữ nguyên 100% tương thích ngược cho chiến lược khác).

## 2. Danh Sách File Đã Tạo / Sửa
- `quantsystem/strategy/builtin/ema_pivot_pullback.py` (`New`): Lớp chiến lược `EmaPivotPullback(BaseStrategy)` + helpers nội bộ (`_format_utc_iso`, `_compute_causal_trend_state`, `_summarize_bars_since_breakout`).
- `quantsystem/strategy/builtin/__init__.py` (`Modified`): Export `EmaPivotPullback` trong `__all__`.
- `quantsystem/strategy/registry.py` (`Modified`): Đăng ký `"ema_pivot_pullback"` với aliases `["pivot_pullback", "ema_pullback"]`, `source="builtin"`.
- `quantsystem/interfaces/cli/backtest_cli.py` (`Modified`): Trong `_single_payload()`, bổ sung `"strategy_diagnostics"` có điều kiện khi `response.result.strategy_diagnostics` không rỗng.

## 3. Contracts & Giao Diện Cho Stage T

### 3.1. Public Interface (`EmaPivotPullback`)
- Kế thừa `BaseStrategy`, khởi tạo `EmaPivotPullback(params=...)` (hoặc qua `StrategyRegistry.create("ema_pivot_pullback" | "pivot_pullback" | "ema_pullback", params=...)`).
- **Tương thích alias tham số**: `default_params` dùng đúng tên theo Spec Mục 8 (`allow_long`, `allow_short`), đồng thời tự động chấp nhận `enable_long` / `enable_short` nếu truyền vào `params`.
- **Thuộc tính chỉ đọc phục vụ kiểm thử**: `.state`, `.trend_state`, `.candidate_level`, `.broken_level`, `.breakout_bar_idx`, `.diagnostics`.
- **Các phương thức chính**:
  - `calculate_indicators(data: pd.DataFrame) -> Dict[str, pd.Series]`: Reset runtime state & trả về `ema_10`, `ema_20`, `ema_50`, `ema_89`, `ema_200`, `atr_14`, `confirmed_pivot_high`, `confirmed_pivot_low`, `trend_state` (100% nhân quả, dùng pure helpers từ `_ema_pivot_pullback_helpers.py`).
  - `generate_signals(data: pd.DataFrame, idx: int) -> Optional[Signal]`: Tự động replay nhân quả các bar trước `start_idx` (`record_diagnostics=False`) khi chạy qua `BacktestEngine` có `warmup_bars > 0` để giữ nguyên parity `trend_state` & `candidate_level` như Pine Script mà không làm phình phễu đếm sau warmup.
  - `on_signal_rejected(signal: Signal, reason: str) -> None`: Ghi nhận vào `signals_rejected_by_engine[reason]` & `signals_rejected_by_engine_total`; luôn giữ `CONSUMED` cho `"gap_protection"`; nếu `restore_quota_on_reject=True` và lý do khác `"gap_protection"` thì hoàn trạng thái `CONSUMED -> WAITING_PULLBACK` cho cùng breakout.
  - `get_diagnostics() -> Dict[str, Any]`: Trả về bản sao mới 100% JSON-serializable.

### 3.2. `default_params` (Khớp Spec Mục 8)
```python
{
    "ema_fast": 10, "ema_trend": 89, "ema_pb_1": 20, "ema_pb_2": 50, "ema_long_term": 200,
    "atr_period": 14, "pivot_left": 5, "pivot_right": 5, "pivot_strict_both_sides": False,
    "use_wick_break": False, "allow_long": True, "allow_short": True,
    "invalidation_mode": "ema50_and_level",  # + "strict_level" (alias "level_only"), "trend_only", "ema20_ema50_cross"
    "max_pullback_bars": None, "touch_tolerance_atr": 0.0,
    "enable_pinbar": True, "enable_engulfing": True, "engulfing_touch_scope": "signal_bar",
    "pinbar_min_wick_ratio": 0.60, "pinbar_max_body_ratio": 0.30,
    "pinbar_max_opp_wick_ratio": 0.20, "pinbar_wick_to_body_min": 2.0,
    "pinbar_require_directional_close": False,
    "engulfing_require_opposite_prev": True, "engulfing_min_body_ratio": 0.50,
    "sl_mode": "candle_extreme",  # hoặc "full_candle_range"
    "sl_buffer_atr": 0.0, "rr_ratio": 3.5, "min_risk_atr": 0.0,
    "exit_on_trend_flip": False,
    "record_near_misses": False, "max_near_miss_records": 500,
    "restore_quota_on_reject": False,
}
```

### 3.3. Cấu Trúc `Signal.metadata` (tự động copy sang `TradeRecord.metadata`)
- `direction` (`"LONG"` | `"SHORT"`), `pattern` (`"PINBAR"` | `"ENGULFING"` | `"PINBAR+ENGULFING"`), `broken_level`, `breakout_timestamp` (ISO-8601 UTC), `signal_timestamp` (ISO-8601 UTC), `bars_since_breakout`, `ema_matched` (`"EMA20"` | `"EMA50"` | `"BOTH"`), `ema_20`, `ema_50`, `atr_14`, `candle_range`, `body_ratio`, `dominant_wick_ratio`, `risk_dist`, `rr_ratio`, `sl_mode`, `engulfing_touch_scope`.

### 3.4. Cấu Trúc `get_diagnostics()`
- **Bộ đếm phễu**: `total_bars`, `trend_flips`, `pivots_confirmed`, `breakouts_triggered`, `breakouts_long`, `breakouts_short`, `invalidated_trend`, `invalidated_structure`, `invalidated_timeout`, `rollovers`, `pullback_level_touches`, `pullback_line_body_passed`, `signals_pinbar`, `signals_engulfing`, `signals_both`, `signals_total`, `signals_long`, `signals_short`, `signals_rejected_risk_guardrail`.
- **Từ chối từ Engine**: `signals_rejected_by_engine: Dict[str, int]`, `signals_rejected_by_engine_total: int`.
- **Phân tích Near-Miss & Phễu**:
  - `near_miss_counts`: `{"body_crossed_level", "no_ema_touch", "body_crossed_ema", "no_pa_pattern", "invalid_sl_tp"}`.
  - `conversion_rates`: `{"touch_to_line_body", "line_body_to_signal", "breakout_to_signal"}`.
  - `bars_since_breakout_stats`: `{"count", "min", "p25", "median", "mean", "p75", "p90", "max", "histogram": {"1_5", "6_10", "11_20", "21_50", "51_plus"}}`.
  - `final_state`: `{"state", "trend_state", "candidate_level", "broken_level"}`.
  - Khi `record_near_misses=True`: bổ sung `near_misses` (giới hạn tối đa `max_near_miss_records`, mặc định 500) và `near_misses_truncated`.
- **Bất biến phễu đảm bảo**: `0 <= signals_total <= pullback_line_body_passed <= pullback_level_touches`.

## 4. Kết Quả Kiểm Chứng (Exit Gate)
- `compileall` (`.\.venv\Scripts\python.exe -m compileall -q main.py quantsystem tests`): `PASS` (exit code 0).
- `unittest` (`.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v`): `33/33 PASS` (0 regression).
- CLI `--list-strategies` (`.\.venv\Scripts\python.exe main.py --list-strategies`): `PASS` — hiển thị đầy đủ `ema_pivot_pullback`, `ema_pullback`, `pivot_pullback`.
- Smoke check nội bộ (`python -c`): `PASS` — kiểm tra registry + aliases, `enable_long`/`enable_short` alias, chạy end-to-end qua `BacktestEngine` sinh lệnh LONG PINBAR có đủ `TradeRecord.metadata` & `BacktestResult.strategy_diagnostics` JSON-serializable, `on_signal_rejected` (`gap_protection` vs `max_positions`), và `_single_payload()` chỉ chèn `strategy_diagnostics` khi non-empty.

## 5. Lưu Ý / Sai Lệch So Với Plan
- **Hỗ trợ mở rộng `invalidation_mode`**: Ngoài 3 giá trị chuẩn Spec Mục 4.3/8/10 (`"ema50_and_level"`, `"strict_level"`, `"trend_only"`), chiến lược hỗ trợ thêm `"level_only"` (alias của `"strict_level"`) và `"ema20_ema50_cross"` để bao phủ toàn bộ biến thể nghiên cứu.
- Không sửa bất kỳ file nào ngoài `Files in Scope` của Stage 2 và không đụng vùng cấm trong `GEMINI.md`.
