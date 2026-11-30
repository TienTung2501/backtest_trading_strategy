# Handoff — Stage T: Verification, Acceptance Tests & Baseline Experiment

> File gọn ≤ 150 dòng làm đầu vào trực tiếp cho phiên Stage D (Architecture Review & Documentation).

## 1. Tóm Tắt Đã Hoàn Thành
- Xây dựng trọn bộ **21 unit tests nghiệm thu** trong `tests/test_ema_pivot_pullback_strategy.py`, bao phủ đầy đủ 6 nhóm tiêu chí của `00_plan.md` và Spec Mục 10 (100% deterministic, không phụ thuộc mạng).
- Không phát hiện bug logic nào trong mã nguồn `quantsystem/`; không sửa đổi bất kỳ file source code sản phẩm nào (đảm bảo tính độc lập Tester/Coder).
- Chạy kiểm chứng toàn bộ suite `compileall` và `unittest discover` đạt **54/54 PASS** (21 test mới + 33 test hiện có, 0 regression).
- Chạy thực nghiệm baseline **chỉ đọc** trên kho dữ liệu thật `storage/candles/` (`BTCUSD 1h/4h/1d`, `ETHUSD 4h/1d`, `SPY 1d`, `GC_F 1d`, `EURUSD_X 1d`) qua `HistoricalDataFeed` + `BacktestEngine` để đo **Signal Funnel**, phân phối `bars_since_breakout` và độ nhạy tham số.

## 2. Kết Quả 6 Nhóm Unit Tests Nghiệm Thu (`tests/test_ema_pivot_pullback_strategy.py`)

| Nhóm | Test Class | Số test | Nội dung kiểm chứng chính | Kết quả |
| :---: | :--- | :---: | :--- | :---: |
| 1 | `TestZeroLookAheadAndPivotCausality` | 3 | Xác nhận `pivot(5,5)` đúng tại `p+5`; chống flat-top/flat-bottom (`strict_both_sides=False/True`); sửa dữ liệu bar `> t` không làm đổi indicator, state hay signal tại `<= t`. | `PASS` |
| 2 | `TestPineScriptParity` | 4 | `trend_state` crossover/crossunder & reset; `use_wick_break=False/True` (Long & Short); warmup replay parity không làm phình diagnostics; `StrategyRegistry` + aliases (`pivot_pullback`, `ema_pullback`, `enable_long/short`). | `PASS` |
| 3 | `TestStructureRolloverAndInvalidation` | 3 | Pivot mới chưa phá không ghi đè `broken_level`; Rollover khi phá `candidate_level`; đủ 4 mode (`ema50_and_level`, `strict_level`/`level_only`, `ema20_ema50_cross`, `trend_only`) + `max_pullback_bars`. | `PASS` |
| 4 | `TestLineBodyConstraintBoundaries` | 3 | Biên chính xác Long & Short (`EMA20`, `EMA50`, `BOTH`), toàn bộ `reject_reason` + `touch_tolerance` + `invalid_bar`; `engulfing_touch_scope="signal_bar"` vs `"pattern_pair"` (giữ chặt thân nến trên bar `t`). | `PASS` |
| 5 | `TestPriceActionSlTpAndEngineIntegration` | 5 | Bullish/Bearish Pinbar & Engulfing; công thức SL/TP 3.5R (`candle_extreme` & `full_candle_range`) + guardrails; `BacktestEngine` SL-before-TP, Gap Protection giữ `CONSUMED`, One-Shot & `on_signal_rejected`. | `PASS` |
| 6 | `TestDiagnosticsFunnelMetadataAndCli` | 3 | Bất biến phễu `0 <= signals_total <= pullback_line_body_passed <= pullback_level_touches`, `near_miss_counts`, `bars_since_breakout_stats`, `TradeRecord.metadata`, backward compat `to_dict()`, CLI `_single_payload()`. | `PASS` |

## 3. Kết Quả Thực Nghiệm Baseline Trên Dữ Liệu Thật (`storage/candles/`, Chỉ Đọc)

*Thiết lập chuẩn: `execution_mode="next_bar_open"`, `enable_gap_protection=True`, `max_positions=1`, `risk_per_trade=1%`, `commission=0.05%`, `slippage=0.02%`, `warmup_bars=215`, `rr_ratio=3.5` (hòa vốn lý thuyết trước phí = `22.22%`).*

### 3.1. Signal Funnel Baseline (Cấu hình mặc định: `ema50_and_level` + `signal_bar` + `candle_extreme`)

| Tài sản / TF | Bars | Breakouts (Rollover) | Level Touches | Line-Body Passed | Signals (P / E) | Trades | Win Rate | PF | Return | Max DD | `bars_since_bo` (Med) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `BTCUSD 1h` | 74,887 | 1,781 | 12,271 | 454 (3.7%) | 112 (98 / 14) | 111 | 18.9% | 0.73 | -27.2% | 31.0% | 11.0 |
| `BTCUSD 4h` | 18,575 | 451 (200) | 2,808 | 132 (4.7%) | 33 (31 / 2) | 33 | 9.1% | 0.32 | -20.4% | 24.1% | 13.0 |
| `ETHUSD 4h` | 18,575 | 415 (178) | 2,729 | 87 (3.2%) | 26 (25 / 1) | 25 | 16.0% | 0.63 | -8.8% | 15.4% | 11.5 |
| `BTCUSD 1d` | 3,986 | 100 (56) | 659 | 6 (0.9%) | 0 (0 / 0) | 0 | 0.0% | 0.00 | +0.0% | 0.0% | — |
| `ETHUSD 1d` | 2,920 | 72 (39) | 428 | 15 (3.5%) | 2 (2 / 0) | 2 | 0.0% | 0.00 | -2.0% | 2.0% | 12.0 |
| `SPY 1d` | 6,374 | 175 (79) | 845 | 40 (4.7%) | 10 (9 / 1) | 8 | 25.0% | 1.19 | +0.7% | 3.4% | 12.5 |
| `GC_F 1d` | 6,193 | 153 (65) | 628 | 15 (2.4%) | 2 (2 / 0) | 1 | 0.0% | 0.00 | -1.2% | 1.2% | 11.0 |
| `EURUSD_X 1d` | 5,567 | 138 (56) | 645 | 58 (9.0%) | 35 (35 / 0) | 23 | 4.3% | 0.26 | -11.8% | 14.6% | 12.0 |

*Phân tích Near-Miss chính (VD `BTCUSD 4h` / `1d`): `body_crossed_level` chiếm **79%–87%** tổng số lần chạm mức (`2,224/2,808` trên 4h; `571/659` trên 1d), tiếp theo là `no_ema_touch` (~12–14%), sau đó mới đến `no_pa_pattern` và `body_crossed_ema`.*

### 3.2. So Sánh Cấu Hình Tham Số (`BTCUSD 4h`, `ETHUSD 4h`, `BTCUSD 1h`)

| Tài sản / TF | Cấu hình | Touches | LB Passed | Signals (P / E) | Trades | Win Rate | PF | Return | Max DD | `bsb` Med / P75 / Max |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `BTCUSD 4h` | `default` (`ema50_and_level`, `signal_bar`, `candle_extreme`) | 2,808 | 132 | 33 (31/2) | 33 | 9.1% | 0.32 | -20.4% | 24.1% | 13.0 / 15.0 / 29 |
| `BTCUSD 4h` | `invalidation_mode="strict_level"` | 414 | 82 | 22 (20/2) | 22 | 9.1% | 0.30 | -14.1% | 15.2% | 12.0 / 15.0 / 28 |
| `BTCUSD 4h` | `invalidation_mode="trend_only"` | 6,180 | 166 | 42 (40/2) | 42 | 11.9% | 0.43 | -21.3% | 24.1% | 14.0 / 23.8 / 65 |
| `BTCUSD 4h` | `engulfing_touch_scope="pattern_pair"` | 2,812 | 133 | 35 (30/5) | 35 | 8.6% | 0.30 | -22.4% | 25.9% | 13.0 / 15.0 / 29 |
| `BTCUSD 4h` | `sl_mode="full_candle_range"` | 2,808 | 132 | 33 (31/2) | 33 | 12.1% | 0.46 | -16.1% | 19.8% | 13.0 / 15.0 / 29 |
| `ETHUSD 4h` | `default` | 2,729 | 87 | 26 (25/1) | 25 | 16.0% | 0.63 | -8.8% | 15.4% | 11.5 / 17.8 / 31 |
| `ETHUSD 4h` | `invalidation_mode="strict_level"` | 354 | 42 | 13 (13/0) | 12 | 8.3% | 0.30 | -8.2% | 9.8% | 10.0 / 11.0 / 18 |
| `ETHUSD 4h` | `invalidation_mode="trend_only"` | 5,785 | 116 | 32 (31/1) | 31 | 12.9% | 0.49 | -14.7% | 20.4% | 14.0 / 18.0 / 44 |
| `ETHUSD 4h` | `engulfing_touch_scope="pattern_pair"` | 2,728 | 89 | 29 (23/6) | 27 | 14.8% | 0.58 | -10.6% | 17.1% | 11.0 / 17.0 / 31 |
| `ETHUSD 4h` | `pair + full_candle_range` | 2,728 | 89 | 29 (23/6) | 27 | 22.2% | 0.92 | -2.5% | 9.6% | 11.0 / 17.0 / 31 |
| `BTCUSD 1h` | `default` | 12,271 | 454 | 112 (98/14) | 111 | 18.9% | 0.73 | -27.2% | 31.0% | 11.0 / 16.3 / 55 |
| `BTCUSD 1h` | `invalidation_mode="strict_level"` | 1,450 | 237 | 60 (56/4) | 60 | 16.7% | 0.57 | -21.8% | 28.2% | 8.0 / 10.3 / 42 |
| `BTCUSD 1h` | `pair + full_candle_range` | 12,289 | 463 | 131 (97/34) | 128 | 14.8% | 0.55 | -44.3% | 48.3% | 11.0 / 17.5 / 64 |

## 4. Nhận Xét & Khuyến Nghị Tham Số Cho Stage D
1. **Xác nhận giá trị của Structure-Based Lifecycle (`ema50_and_level`, `max_pullback_bars=None`)**: Phân phối `bars_since_breakout` thực tế ổn định quanh **median 11–13 nến** (`p75 ≈ 15–18 nến`) trên mọi khung (`1h/4h/1d`). Nếu fix cứng `N = 10` nến sẽ mất >60% setup hợp lệ; ngược lại `trend_only` sinh setup quá cũ (tới 65 nến) còn `strict_level` cắt mất 33–50% tín hiệu và hạ PF trên `ETHUSD 4h` (`0.63 → 0.30`) lẫn `BTCUSD 1h` (`0.73 → 0.57`). **Khuyến nghị giữ mặc định `invalidation_mode="ema50_and_level"`.**
2. **Hai tham số nhạy cảm (`sl_mode` & `engulfing_touch_scope`)**:
   - `engulfing_touch_scope="signal_bar"` giữ đúng tuyệt đối đặc tả 1 nến nhưng khiến Engulfing cực hiếm (`1–2` lệnh trên 18.5k nến 4h); bật `"pattern_pair"` tăng Engulfing **2.4x–6x** — khuyến nghị ghi rõ trong tài liệu Stage D là giữ `"signal_bar"` làm mặc định chuẩn Spec và dùng `"pattern_pair"` khi nghiên cứu cụm 2 nến.
   - `sl_mode="candle_extreme"` nên giữ làm mặc định chuẩn Spec (tốt hơn trên `BTCUSD 1h` PF `0.73` vs `0.55`), còn `"full_candle_range"` hữu ích cho khung 4h nhiều râu quét (`BTCUSD 4h` PF `0.32 → 0.46`; `ETHUSD 4h` + `pattern_pair` PF `0.92`).
3. **Đánh giá thực tế chạy máy 100% ở R:R = 3.5**: Với điều kiện Line-Body tuyệt đối (`touch_tolerance_atr=0.0`) và SL sát đầu râu không buffer (`sl_buffer_atr=0.0`), hầu hết tài sản Crypto/FX đạt WR `9–19%` (dưới mức hòa vốn `22.22%`), chỉ `SPY 1d` đạt `WR 25.0% / PF 1.19`. Do đó cơ chế `record_near_misses=True` + `TradeRecord.metadata` phát huy đúng vai trò **Machine Filter + Human Verification** đã nêu ở Spec Mục 1.

## 5. Kết Quả Exit Gate
- `compileall`: `PASS` (exit code 0).
- `unittest discover -s tests -p "test_*.py" -v`: **`54/54 PASS`** (0 failures, 0 errors).
- Vùng cấm (`storage/candles/`, `run.yaml`, `run_portfolio_trendfollowing_research.yaml`, `results/`): **Nguyên vẹn, không có thay đổi hay file rác**.
