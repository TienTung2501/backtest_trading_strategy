# Handoff — Stage 01: Domain Diagnostics Plumbing & Pure Helpers

> File gọn ≤ 150 dòng làm đầu vào trực tiếp cho phiên Stage 2.

## 1. Tóm Tắt Đã Hoàn Thành
- Mở rộng Domain không xâm lấn (`TradeRecord`, `BacktestResult`, `BacktestEngine`) để truyền `Signal.metadata` vào `TradeRecord.metadata` và thu thập `strategy.get_diagnostics()` vào `BacktestResult.strategy_diagnostics`.
- Bảo toàn 100% tương thích ngược: cả `TradeRecord.to_dict()` và `BacktestResult.to_dict()` chỉ chèn key `"metadata"` / `"strategy_diagnostics"` khi dict không rỗng.
- Tạo mới module tính toán thuần `_ema_pivot_pullback_helpers.py` chứa đầy đủ chỉ báo nhân quả (EMA, Wilder ATR, Causal Pivot High/Low 5/5 chống flat-top) và các hàm nhận diện Price Action + Line-Body + SL/TP 3.5R, xử lý đầy đủ edge cases (`NaN`, `range <= 0`, chia cho 0, dữ liệu rỗng, sai số float).

## 2. Danh Sách File Đã Tạo / Sửa
- `quantsystem/domain/entities/trade.py` (`Modified`): Thêm `TradeRecord.metadata: Dict[str, Any] = field(default_factory=dict)`; chỉ serialize `"metadata"` trong `to_dict()` khi non-empty.
- `quantsystem/domain/services/backtest_result.py` (`Modified`): Thêm `BacktestResult.strategy_diagnostics: Dict[str, Any] = field(default_factory=dict)`; chỉ serialize `"strategy_diagnostics"` trong `to_dict()` khi non-empty.
- `quantsystem/domain/services/backtest_engine.py` (`Modified`): Truyền `metadata=dict(meta)` khi khởi tạo `TradeRecord` trong `_open_position()`; gọi `strategy.get_diagnostics()` (nếu callable và trả về `dict`) và copy vào `BacktestResult.strategy_diagnostics` trong `_build_result()`.
- `quantsystem/strategy/builtin/_ema_pivot_pullback_helpers.py` (`New`): Module pure helpers cho chiến lược EMA Pivot Pullback.

## 3. Contracts & Signatures Cho Stage Kế Tiếp (Stage 2)

### 3.1. Domain Plumbing
- `TradeRecord.metadata: Dict[str, Any]` — tự động nhận bản sao nông từ `Signal.metadata` khi `BacktestEngine._open_position()` mở lệnh.
- `BacktestResult.strategy_diagnostics: Dict[str, Any]` — tự động nhận bản sao nông từ `strategy.get_diagnostics() -> Dict[str, Any]` sau khi `BacktestEngine.run()` kết thúc.

### 3.2. Pure Helpers (`quantsystem/strategy/builtin/_ema_pivot_pullback_helpers.py`)
```python
@dataclass(frozen=True)
class LineBodyCheckResult:
    passed: bool
    touched_level: bool
    ema_matched: Optional[str]    # "EMA20" | "EMA50" | "BOTH" | None
    reject_reason: Optional[str]  # None | "invalid_bar" | "no_level_touch" | "body_crossed_level" | "no_ema_touch" | "body_crossed_ema"

def compute_ema(close: pd.Series, span: int) -> pd.Series: ...
def compute_wilder_atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series: ...
def compute_causal_pivot_high(high: pd.Series, left: int = 5, right: int = 5, strict_both_sides: bool = False) -> pd.Series: ...
def compute_causal_pivot_low(low: pd.Series, left: int = 5, right: int = 5, strict_both_sides: bool = False) -> pd.Series: ...

def evaluate_line_body_constraint(
    open_: float,
    high: float,
    low: float,
    close: float,
    level: float,
    ema_20: Optional[float],
    ema_50: Optional[float],
    direction: str,                         # "LONG" | "SHORT"
    touch_tolerance: float = 0.0,
    touch_extreme_override: Optional[float] = None,
) -> LineBodyCheckResult: ...

def detect_pinbar(
    open_: float,
    high: float,
    low: float,
    close: float,
    direction: str,
    min_wick_ratio: float = 0.60,
    max_body_ratio: float = 0.30,
    max_opp_wick_ratio: float = 0.20,
    wick_to_body_min: float = 2.0,
    require_directional_close: bool = False,
) -> bool: ...

def detect_engulfing(
    prev_open: float,
    prev_close: float,
    open_: float,
    high: float,
    low: float,
    close: float,
    direction: str,
    require_opposite_prev: bool = True,
    min_body_ratio: float = 0.50,
) -> bool: ...

def compute_sl_tp(
    high: float,
    low: float,
    close: float,
    direction: str,
    sl_mode: str = "candle_extreme",        # "candle_extreme" | "full_candle_range"
    sl_buffer: float = 0.0,
    rr_ratio: float = 3.5,
    min_risk: float = 0.0,
) -> Optional[Tuple[float, float, float]]: ...  # (stop_loss, take_profit, risk_dist)
```

### 3.3. Quyết Định Kỹ Thuật Đã Chốt Ở Stage 1
- **Causal Pivot chống flat-top**: Sử dụng `np.lib.stride_tricks.sliding_window_view` xét cửa sổ `[p - left, p + right]` và ghi kết quả tại bar xác nhận `t = p + right`. Điều kiện mặc định `strict_both_sides=False` dùng `>` bên trái và `>=` bên phải (đối xứng `<` / `<=` cho pivot low), đảm bảo chỉ bắn tối đa 1 lần trên đỉnh/đáy phẳng và 0% look-ahead.
- **Dung sai số học float**: Dùng `_FLOAT_TOL = 1e-10` cho so sánh tỷ lệ thân/râu trong `detect_pinbar` và `detect_engulfing` để tránh lỗi IEEE-754 tại biên chính xác (VD: `100.6 - 100.0 = 0.5999999999999943`), trong khi giữ so sánh giá trực tiếp chính xác trong `evaluate_line_body_constraint`.
- **Fallback an toàn cho `touch_extreme_override`**: Nếu `touch_extreme_override` là `None` hoặc non-finite (`NaN`), tự động fallback về `low`/`high` của nến `t`.

## 4. Kết Quả Kiểm Chứng (Exit Gate)
- `compileall` (`.\.venv\Scripts\python.exe -m compileall -q main.py quantsystem tests`): `PASS` (exit code 0).
- `unittest` (`.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v`): `33/33 PASS` (0 regression).
- Smoke check bổ sung (`python -c`): `PASS` — đã xác minh pivot causality/zero look-ahead, chống flat-top, Wilder ATR warmup, Line-Body (Long/Short + `BOTH` + đủ 4 reject_reason + `touch_extreme_override`), Pinbar/Engulfing, SL/TP 3.5R ở cả 2 mode, `TradeRecord.metadata` & `BacktestResult.strategy_diagnostics` end-to-end qua `BacktestEngine`.

## 5. Lưu Ý / Sai Lệch So Với Plan
- Không có sai lệch so với `00_plan.md`.
- Stage 2 chỉ cần gọi trực tiếp các helper trên khi xây dựng `EmaPivotPullback(BaseStrategy)`, đăng ký vào `StrategyRegistry` và nối `result.strategy_diagnostics` trong `backtest_cli.py`.
