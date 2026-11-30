# Handoff — Stage 00: Discovery & Detailed Plan

> File gọn ≤ 150 dòng làm đầu vào tối thiểu cho phiên Stage 1.

## 1. Tóm Tắt Đã Hoàn Thành
- Đã hoàn thiện Spec chiến lược tại `docs/specs/ema_pivot_pullback_spec.md` dựa trên Pine Script v5 `"EMA & Trend Pro"` và đầy đủ yêu cầu Pullback Price Action (Long & Short đối xứng, Line-Body constraint trên đường đỉnh/đáy + EMA 20/50, Pinbar/Engulfing, Fixed SL toàn cây nến & Fixed TP 3.5R, Signal Funnel Diagnostics).
- Đã khảo sát trực tiếp các điểm tích hợp trong `QuantSystem`: `BaseStrategy`, `Signal`, `TradeRecord`, `BacktestResult`, `BacktestEngine`, `StrategyRegistry`, `RunBacktestUseCase`, `backtest_cli.py`, và danh sách dữ liệu sẵn có trong `storage/candles/` (`BTCUSD`, `ETHUSD`, `ADAUSD`, `BNBUSD`, `SPY`, `QQQ`, `GC_F`...).
- Đã phát hiện 2 khoảng trống kiến trúc quan trọng: `TradeRecord` chưa lưu `Signal.metadata` và `BacktestResult` chưa thu thập `strategy_diagnostics` — đã đưa vào phạm vi mở rộng không xâm lấn ở Stage 1.
- Đã lập Master Plan 4 giai đoạn thực thi (`Stage 1 -> Stage 2 -> Stage T -> Stage D`) tại `00_plan.md` và khởi tạo `progress.md`.

## 2. Danh Sách File Đã Tạo / Sửa
- `docs/specs/ema_pivot_pullback_spec.md` (`New`): Đặc tả đầy đủ toán học, State Machine, Diagnostics Funnel và 6 tiêu chí nghiệm thu.
- `docs/plans/20261129_ema-pivot-pullback/00_plan.md` (`New`): Master Plan, Architecture Mapping & Gap Analysis, phân rã Stage 1, 2, T, D.
- `docs/plans/20261129_ema-pivot-pullback/progress.md` (`New`): Bảng tiến độ sống & Decision Log.
- `docs/plans/20261129_ema-pivot-pullback/handoff_stage_00.md` (`New`): Tài liệu bàn giao cho Stage 1.
- *(Chưa sửa bất kỳ file code hay test nào theo đúng luật Stage 0.)*

## 3. Contracts & Signatures Cho Stage Kế Tiếp (Stage 1)
Stage 1 cần tạo/mở rộng đúng 4 file sau:
1. `quantsystem/domain/entities/trade.py`:
   - Thêm `metadata: Dict[str, Any] = field(default_factory=dict)` vào `TradeRecord`.
   - Trong `TradeRecord.to_dict()`: chỉ thêm `"metadata": dict(self.metadata)` khi `self.metadata` không rỗng (đảm bảo 100% tương thích test/report hiện có).
2. `quantsystem/domain/services/backtest_result.py`:
   - Thêm `strategy_diagnostics: Dict[str, Any] = field(default_factory=dict)` vào `BacktestResult`.
3. `quantsystem/domain/services/backtest_engine.py`:
   - Trong `_open_position(...)`: truyền `metadata=dict(signal.metadata) if isinstance(signal.metadata, dict) else {}` khi khởi tạo `TradeRecord`.
   - Trong `_build_result(strategy, data, start_idx)`: nếu `hasattr(strategy, "get_diagnostics") and callable(strategy.get_diagnostics)`, lưu kết quả (copy dict) vào `BacktestResult.strategy_diagnostics`.
4. `quantsystem/strategy/builtin/_ema_pivot_pullback_helpers.py` *(New)*:
   - `LineBodyCheckResult` (frozen dataclass: `passed: bool`, `touched_level: bool`, `ema_matched: Optional[str]`, `reject_reason: Optional[str]`).
   - `compute_ema(close: pd.Series, span: int) -> pd.Series` (`ewm(span=span, adjust=False).mean()`).
   - `compute_wilder_atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series` (Wilder RMA khớp `ta.atr(14)` TradingView).
   - `compute_causal_pivot_high(high: pd.Series, left: int = 5, right: int = 5) -> pd.Series` và `compute_causal_pivot_low(low: pd.Series, left: int = 5, right: int = 5) -> pd.Series`: chỉ ghi nhận tại bar xác nhận `t = p + right`, nghiêm ngặt chống look-ahead và không lặp flat-top.
   - `evaluate_line_body_constraint(...) -> LineBodyCheckResult`: hỗ trợ cả Long/Short, `touch_tolerance` và `touch_extreme_override` (cho `engulfing_touch_scope="pattern_pair"`).
   - `detect_pinbar(...) -> bool`, `detect_engulfing(...) -> bool`.
   - `compute_sl_tp(...) -> Optional[Tuple[float, float, float]]`: trả `(stop_loss, take_profit, risk_dist)` hỗ trợ `sl_mode` (`"candle_extreme"` / `"full_candle_range"`), `sl_buffer`, `rr_ratio=3.5`, `min_risk`.

## 4. Kết Quả Kiểm Chứng (Exit Gate)
- `compileall`: `N/A` (Stage 0 chỉ lập kế hoạch, không sửa source code).
- `unittest`: `N/A`.
- Kiểm chứng bổ sung: Đã đối chiếu trực tiếp toàn bộ file đích (`trade.py`, `backtest_result.py`, `backtest_engine.py`, `registry.py`, `backtest_cli.py`, `breakout_retest.py`, `session_liquidity_sweep.py`).

## 5. Lưu Ý / Sai Lệch So Với Plan (Nếu Có)
- Nếu người dùng có yêu cầu đổi mặc định `sl_mode` hoặc `engulfing_touch_scope` trước khi chạy Stage 1, cập nhật ngay vào `progress.md` (Decision Log) và `docs/specs/ema_pivot_pullback_spec.md`.
- Lưu ý trong Stage 1 không sửa `quantsystem/strategy/legacy/`, `run.yaml`, hay `storage/candles/`.

## 6. Prompt Khởi Chạy Phiên Tiếp Theo (`Stage 1`)

```text
Áp dụng skill staged-task-execution. Tiếp tục thực hiện **Stage 1: Domain Diagnostics Plumbing & Pure Helpers** cho task `docs/plans/20261129_ema-pivot-pullback/`.
Chỉ đọc `progress.md`, mục Stage 1 trong `00_plan.md` và `handoff_stage_00.md`, thực hiện đúng phạm vi Stage 1, chạy Exit Gate, ghi `handoff_stage_01.md` rồi dừng lại.
```
