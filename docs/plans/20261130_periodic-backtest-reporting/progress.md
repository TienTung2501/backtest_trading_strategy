# Progress Tracker: Báo Cáo Theo Kỳ (Monthly / Quarterly) & Tổng Hợp Cuối Kỳ

- **Task Folder**: `docs/plans/20261130_periodic-backtest-reporting/`
- **Master Plan**: [00_plan.md](./00_plan.md)
- **Spec Nguồn**: [periodic_backtest_reporting_spec.md](../../specs/periodic_backtest_reporting_spec.md)
- **Trạng thái tổng thể**: `DONE` *(Hoàn tất toàn bộ Stage 0 -> Stage D; `compileall` PASS, `80/80` unit tests PASS, `6/6` real-data CLI smoke tests PASS, VERDICT: `READY_TO_COMMIT`)*

## 1. Bảng Tiến Độ Các Stage

| Stage | Nội dung | Trạng thái | Handoff Artifact | Cập nhật cuối |
| :--- | :--- | :---: | :--- | :--- |
| Stage 0 | Discovery & Detailed Plan | `DONE` | [handoff_stage_00.md](./handoff_stage_00.md) | 2026-11-30 |
| Stage 1 | Domain Periodic Engine, Portfolio Attribution & Config | `DONE` | [handoff_stage_01.md](./handoff_stage_01.md) | 2026-11-30 |
| Stage 2 | Reporting Plugins & Dashboard Visualization | `DONE` | [handoff_stage_02.md](./handoff_stage_02.md) | 2026-11-30 |
| Stage 3 | CLI Integration, Terminal Formatter, README & Periodic CSV | `DONE` | [handoff_stage_03.md](./handoff_stage_03.md) | 2026-11-30 |
| Stage T | Verification, Acceptance Tests & Real-Data CLI Smoke Test | `DONE` | [handoff_stage_test.md](./handoff_stage_test.md) | 2026-11-30 |
| Stage D | Architecture Review & Documentation | `DONE` | [handoff_stage_docs.md](./handoff_stage_docs.md) | 2026-11-30 |

## 2. Nhật Ký Quyết Định Kỹ Thuật (Decision Log)

- **[Stage 0]**: Chốt Spec v1.1 theo 4 quyết định của người dùng: (1) hai chế độ theo kỳ là `monthly` (`YYYY-MM`) và `quarterly` (`YYYY-Q1..Q4`), giữ tùy chọn `full`; (2) **Full Backtest Consolidated Summary luôn hiển thị ở cuối cùng**, đặt mặc định `ReportConfig.period_mode = "monthly"`; (3) chế độ `portfolio` dùng kiến trúc 2 tầng (Phương án B: Mức 1 trên Terminal/`README.md`, Mức 2 `leg_periods` trong JSON & `*_periods_<mode>_legs.csv`); (4) biểu đồ chỉ chuyển đổi panel return trong `*_dashboard.<fmt>` giữa Monthly/Quarterly và sửa lỗi mất kỳ đầu tiên.
- **[Stage 0]**: Chốt sử dụng Continuous Backtest + Mark-to-Market Periodic Attribution (không reset vốn hay ép đóng lệnh cuối kỳ) kèm boundary carry-over `start_equity[k] = end_equity[k-1]` để đảm bảo khớp 100% compounding return, equity conservation, closed trades và global drawdown.
- **[Stage 0]**: Chốt mở rộng `RunPortfolioBacktestUseCase` lưu bar-level attribution (`leg_bar_pnl_contributions`, `leg_bar_weights`, `bar_rebalance_costs`) cho Mức 2 chính xác tuyệt đối, kèm graceful fallback (`target_weight_estimate` / `unavailable`) để không vỡ `tests/test_portfolio_institutional_report.py`.
- **[Stage 0]**: Tách Code thành 3 lát cắt gọn (`Stage 1`: Domain/App/Config — 4 file; `Stage 2`: Reporting/Viz — 5 file; `Stage 3`: CLI + module mới `report_formatter.py` — 2 file) để giữ context sạch và không làm phình `backtest_cli.py`.
- **[Targeted Fix 1]**: Sửa tận gốc lỗi bảo toàn sổ cái `end_of_backtest` tại `quantsystem/domain/services/backtest_engine.py` bằng `_sync_terminal_equity_record()` ngay sau `_close_all_positions(..., reason="end_of_backtest")` để đồng bộ `self.equity`, `self._hwm` (tính từ đỉnh trước bar cuối) và `self.equity_history[-1]` (`equity`, `capital`, `high_water_mark`, `drawdown`, `open_positions`) khớp tuyệt đối với `final_capital`.
- **[Stage D]**: Hoàn thiện 2 điểm polish từ review độc lập (`_resolve_global_drawdown_series` neo `initial_capital` khi `drawdown_curve=None` + dọn dead code tại `reporting.py`; chuyển `pd.to_datetime(..., utc=True)` lên trước `.sort_index()` tại `visualization.py`), cập nhật Spec sang `Implemented` cùng 3 tài liệu hướng dẫn/báo cáo; tái xác minh `compileall` PASS & `80/80` unit tests PASS.

## 3. Vấn Đề Mở / Rủi Ro Theo Dõi

- Không còn blocker mở (đã kiểm chứng strict JSON `allow_nan=False` trên toàn bộ unit test & 6/6 kịch bản CLI thực nghiệm; không chạm `run.yaml` hay `run_portfolio_trendfollowing_research.yaml`).
