# Progress Tracker: Chiến Lược EMA Pivot Pullback

- **Task Folder**: `docs/plans/20261129_ema-pivot-pullback/`
- **Master Plan**: [00_plan.md](./00_plan.md)
- **Spec Nguồn**: [ema_pivot_pullback_spec.md](../../specs/ema_pivot_pullback_spec.md)
- **Trạng thái tổng thể**: `DONE`

## 1. Bảng Tiến Độ Các Stage

| Stage | Nội dung | Trạng thái | Handoff Artifact | Cập nhật cuối |
| :--- | :--- | :---: | :--- | :--- |
| Stage 0 | Discovery & Detailed Plan | `DONE` | [handoff_stage_00.md](./handoff_stage_00.md) | 2026-11-29 |
| Stage 1 | Domain Diagnostics Plumbing & Pure Helpers | `DONE` | [handoff_stage_01.md](./handoff_stage_01.md) | 2026-11-29 |
| Stage 2 | Strategy Core, Registry & CLI Output | `DONE` | [handoff_stage_02.md](./handoff_stage_02.md) | 2026-11-29 |
| Stage T | Verification, Acceptance Tests & Baseline Experiment | `DONE` | [handoff_stage_test.md](./handoff_stage_test.md) | 2026-11-29 |
| Stage D | Architecture Review & Documentation | `DONE` | [handoff_stage_docs.md](./handoff_stage_docs.md) | 2026-11-29 |

## 2. Nhật Ký Quyết Định Kỹ Thuật (Decision Log)

- **[Stage 0]**: Chốt thiết kế tách `candidate_level` và `broken_level` cùng Structure-Based Invalidation (mặc định `invalidation_mode="ema50_and_level"`, `max_pullback_bars=None`) thay cho fix cứng `N` nến.
- **[Stage 0]**: Chốt cơ chế truyền Audit Metadata & Phễu lọc không phá vỡ tương thích ngược bằng cách bổ sung field tùy chọn `TradeRecord.metadata` và `BacktestResult.strategy_diagnostics` (chỉ serialize khi non-empty).
- **[Stage 0]**: Tách toàn bộ hàm tính chỉ báo nhân quả (Wilder ATR, Causal Pivot 5/5) và bộ nhận diện hình học (Line-Body, Pinbar, Engulfing, SL/TP 3.5R) sang `_ema_pivot_pullback_helpers.py` để Stage 1 và Stage T kiểm thử độc lập, gọn sạch.
- **[Stage T]**: Xác minh 54/54 unit tests PASS (21 test nghiệm thu mới trên 6 nhóm) và chạy thực nghiệm baseline trên `BTCUSD`/`ETHUSD`/`SPY`/`GC_F`/`EURUSD_X`; xác nhận `invalidation_mode="ema50_and_level"` cho cân bằng tốt nhất (`bars_since_breakout` median 11–13 nến), giữ mặc định `sl_mode="candle_extreme"` và `engulfing_touch_scope="signal_bar"` kèm tùy chọn so sánh `"full_candle_range"` / `"pattern_pair"`.
- **[Stage D]**: Review độc lập đạt **`READY_TO_COMMIT`** (0 lỗi Critical/Major; PASS toàn bộ 6 tiêu chí CleanArch/ZeroLookAhead/EdgeCases/BackwardCompat/ForbiddenZones/TypeHints). Chốt trạng thái `docs/specs/ema_pivot_pullback_spec.md` sang `Implemented (v1.0 — Verified 2026-11-29)`, đồng bộ đầy đủ schema/params/CLI/baseline và cập nhật mục lục tài liệu `docs/muc_luc_tai_lieu_20260406.md`.

## 3. Vấn Đề Mở / Backlog Sau Release

- *(Đã đóng)* Xác nhận mặc định `sl_mode` (`"candle_extreme"`) và `engulfing_touch_scope` (`"signal_bar"`), cùng tương thích ngược `TradeRecord.to_dict()` — đã nghiệm thu 100% ở Stage 1/T.
- *(Backlog polish nhỏ — không chặn commit)*: Bổ sung `math.isfinite` cho tham số float tại `ema_pivot_pullback.py:224-231` và dọn thuộc tính `_candidate_confirm_idx` chưa sử dụng.
