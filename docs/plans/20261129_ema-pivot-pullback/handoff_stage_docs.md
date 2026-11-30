# Handoff — Stage D: Architecture Review & Documentation (Final)

> Tài liệu đóng gói bàn giao cuối cùng cho Master Plan `20261129_ema-pivot-pullback`.

## 1. Kết Quả Independent Architecture Review

- **Verdict:** **`READY_TO_COMMIT`**
- **Critical / Major Issues:** `None`
- **Checklist kiểm duyệt:**
  - `CleanArch`: **PASS** — Phụ thuộc 1 chiều đúng chuẩn (`interfaces -> application -> domain`, strategy trong `quantsystem/strategy/builtin/`, pure helpers tách riêng).
  - `ZeroLookAhead`: **PASS** — `pivot(5, 5)` xác nhận nhân quả tại `t = p + 5`, warmup replay nhân quả (`record_diagnostics=False`), tín hiệu khớp `next_bar_open`.
  - `EdgeCases`: **PASS** — Xử lý an toàn `NaN`, `range <= 0`, chia cho 0, `risk_dist <= 0`, flat-top pivot, UTC ISO-8601.
  - `BackwardCompat`: **PASS** — `TradeRecord.metadata` và `BacktestResult.strategy_diagnostics` mặc định rỗng và chỉ serialize vào `to_dict()` / `_single_payload()` khi non-empty; 33/33 test cũ không đổi.
  - `ForbiddenZones`: **PASS** — Không chỉnh sửa `storage/candles/`, `.env*`, `live_execution.py`, `quantsystem/strategy/legacy/`, `run.yaml`, `run_portfolio_trendfollowing_research.yaml`.
  - `TypeHints`: **PASS** — Đầy đủ type hints cho public & internal APIs.
- **Kiểm chứng tự động (Stage T):** `compileall` PASS, **`54/54` unit tests PASS** (21 test nghiệm thu mới + 33 test hiện có, 0 regression).

## 2. Toàn Bộ File Đã Tạo / Sửa Trong Master Plan

| Stage | File | Trạng thái | Vai trò chính |
| :---: | :--- | :---: | :--- |
| 0 | `docs/plans/20261129_ema-pivot-pullback/00_plan.md` | New | Master Plan & kiến trúc phân rã 5 Stage |
| 0 | `docs/plans/20261129_ema-pivot-pullback/progress.md` | New → Done | Bảng theo dõi tiến độ & Decision Log |
| 0 | `docs/plans/20261129_ema-pivot-pullback/handoff_stage_00.md` | New | Handoff Stage 0 |
| 1 | `quantsystem/domain/entities/trade.py` | Modified | Thêm `TradeRecord.metadata` (tương thích ngược) |
| 1 | `quantsystem/domain/services/backtest_result.py` | Modified | Thêm `BacktestResult.strategy_diagnostics` (tương thích ngược) |
| 1 | `quantsystem/domain/services/backtest_engine.py` | Modified | Copy `Signal.metadata` → `TradeRecord`, thu `strategy.get_diagnostics()` |
| 1 | `quantsystem/strategy/builtin/_ema_pivot_pullback_helpers.py` | New | Chỉ báo nhân quả (EMA, Wilder ATR, Causal Pivot 5/5) & Price Action pure helpers |
| 1 | `docs/plans/20261129_ema-pivot-pullback/handoff_stage_01.md` | New | Handoff Stage 1 |
| 2 | `quantsystem/strategy/builtin/ema_pivot_pullback.py` | New | `EmaPivotPullback(BaseStrategy)` + State Machine + Signal Funnel + Near-Miss Audit |
| 2 | `quantsystem/strategy/builtin/__init__.py` | Modified | Export `EmaPivotPullback` |
| 2 | `quantsystem/strategy/registry.py` | Modified | Đăng ký `"ema_pivot_pullback"` + aliases `"pivot_pullback"`, `"ema_pullback"` |
| 2 | `quantsystem/interfaces/cli/backtest_cli.py` | Modified | Nối `strategy_diagnostics` vào `_single_payload()` khi non-empty |
| 2 | `docs/plans/20261129_ema-pivot-pullback/handoff_stage_02.md` | New | Handoff Stage 2 |
| T | `tests/test_ema_pivot_pullback_strategy.py` | New | 21 unit tests nghiệm thu trên 6 nhóm theo Spec Mục 10 |
| T | `docs/plans/20261129_ema-pivot-pullback/handoff_stage_test.md` | New | Handoff Stage T & bảng kết quả thực nghiệm Signal Funnel |
| D | `docs/specs/ema_pivot_pullback_spec.md` | Modified | Chốt Spec `Implemented (v1.0)`, đồng bộ đầy đủ params/schema/CLI/baseline |
| D | `docs/muc_luc_tai_lieu_20260406.md` | Modified | Bổ sung mục lục trỏ đến `docs/specs/ema_pivot_pullback_spec.md` |
| D | `docs/plans/20261129_ema-pivot-pullback/handoff_stage_docs.md` | New | Handoff tổng kết Stage D & checklist bàn giao |

## 3. Tóm Tắt Tài Liệu Đã Cập Nhật

- **`docs/specs/ema_pivot_pullback_spec.md`**:
  - Chuyển trạng thái sang `Implemented (v1.0 — Verified 2026-11-29 | 54/54 tests PASS | Review READY_TO_COMMIT)`.
  - Đồng bộ đầy đủ `invalidation_mode` (`ema50_and_level`, `strict_level` / alias `level_only`, `ema20_ema50_cross`, `trend_only`).
  - Đồng bộ đầy đủ `default_params` (`ema_long_term`, `pivot_strict_both_sides`, `max_near_miss_records`, `restore_quota_on_reject`), alias tham số (`enable_long`/`enable_short`) và registry aliases (`pivot_pullback`, `ema_pullback`).
  - Đồng bộ toàn bộ schema `strategy_diagnostics`, `TradeRecord.metadata`, `near_misses` (bao gồm `invalid_sl_tp`, `near_misses_truncated`, `conversion_rates`, `bars_since_breakout_stats`, `final_state`).
  - Bổ sung hướng dẫn chạy CLI, trích xuất JSON audit (Mục 7.4), bảng tóm tắt thực nghiệm Signal Funnel baseline, khuyến nghị giữ mặc định (`ema50_and_level`, `signal_bar`, `candle_extreme`) và backlog polish (Mục 11).
- **`docs/muc_luc_tai_lieu_20260406.md`**:
  - Thêm liên kết tới `docs/specs/ema_pivot_pullback_spec.md` trong Mục 2 (*Tài liệu chuyên đề*).

## 4. Hướng Dẫn Chạy Nhanh & Đọc Signal Funnel / Audit Metadata

```powershell
# Kiểm tra registry
.\.venv\Scripts\python.exe main.py --list-strategies

# Chạy backtest baseline (mặc định: ema50_and_level, signal_bar, candle_extreme)
.\.venv\Scripts\python.exe main.py --config run.yaml --strategy ema_pivot_pullback --symbol BTCUSD --timeframe 4h --warmup 215

# Chạy kèm Near-Miss Audit để kiểm chứng thủ công trên TradingView
.\.venv\Scripts\python.exe main.py --config run.yaml --strategy ema_pivot_pullback --symbol BTCUSD --timeframe 4h --warmup 215 `
  --set-param record_near_misses=true --set-param max_near_miss_records=200
```

Đọc nhanh `strategy_diagnostics` và `trades[].metadata` từ file `<run_slug>_summary.json` mới nhất trong `results/`:
```powershell
.\.venv\Scripts\python.exe -c "
import json, glob
p = sorted(glob.glob('results/**/*_summary.json', recursive=True))[-1]
d = json.load(open(p, encoding='utf-8'))
print('Summary:', p)
print('Funnel:', d['strategy_diagnostics']['conversion_rates'], d['strategy_diagnostics']['near_miss_counts'])
print('Bars since breakout:', d['strategy_diagnostics']['bars_since_breakout_stats'])
print('First trade metadata:', d['trades'][0].get('metadata') if d['trades'] else None)
"
```

## 5. Backlog Polish Nhỏ (Không Chặn Commit)

1. Bổ sung kiểm tra `math.isfinite` cho các tham số float đầu vào tại `quantsystem/strategy/builtin/ema_pivot_pullback.py:224-231` để chặn giá trị `NaN`/`inf` truyền qua `params`.
2. Dọn thuộc tính `_candidate_confirm_idx` hiện chưa sử dụng trong `EmaPivotPullback`.
