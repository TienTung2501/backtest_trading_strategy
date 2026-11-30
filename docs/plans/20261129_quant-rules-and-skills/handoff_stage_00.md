# Handoff — Stage 0: Discovery & Detailed Plan (Rev 2 — Portability-First)

> Giữ file này gọn **≤ 150 dòng** để phiên kế tiếp nạp context nhanh, không phình token.

## 1. Tóm Tắt Đã Hoàn Thành
- Khảo sát hiện trạng `.agents/` (2 workflow rules/skills) và đặc tả Antigravity Customization (`agy-customizations`: 24 KB/rule cap, 20,000-token rules budget, Progressive Disclosure).
- Cập nhật Master Plan theo yêu cầu **Zero Repo Coupling / Portability-First** của người dùng: toàn bộ **7 Quant Rules + 11 Quant Skills** được thiết kế 100% chuẩn ngành Quantitative Trading, hoàn toàn độc lập với mã nguồn hiện tại để tái sử dụng cho mọi hệ thống Quant tương lai (hoặc đóng gói thành Plugin độc lập).

## 2. Danh Sách File Đã Tạo / Sửa
- `docs/plans/20261129_quant-rules-and-skills/00_plan.md` (`Modified`): Master Plan Rev 2 chuẩn Portability-First, phân rã Stage 1–4, T, D kèm Portability Assertion Gate.
- `docs/plans/20261129_quant-rules-and-skills/progress.md` (`Modified`): Cập nhật Decision Log Rev 2 và tiến độ.
- `docs/plans/20261129_quant-rules-and-skills/handoff_stage_00.md` (`Modified`): Bàn giao Stage 0 cho Stage 1.

## 3. Contracts & Quy Chuẩn Bắt Buộc Cho Mọi Stage Sau
- **Zero Repo Coupling (Bất biến tuyệt đối)**:
  - **CẤM** nhắc tới đường dẫn, class, CLI hoặc config riêng của dự án hiện tại (`quantsystem`, `ThreeLayerRiskEngine`, `RunValidationProtocolUseCase`, `backtest_cli.py`, `--validation-protocol`, `storage/candles/`, `run.yaml`, v.v.) trong bất kỳ file Rule, Skill, `resources/` hay `references/` nào.
  - Chỉ dùng **khái niệm & kiến trúc chuẩn ngành**: *Market Data Store*, *Signal / Forecast Layer*, *Position Sizing & Risk Engine*, *Portfolio Allocator*, *Backtest / Execution Simulator*, *Paper / Live Execution Gateway*.
  - Trong mỗi Skill, bước đầu luôn hướng dẫn Agent: *"Tự khảo sát codebase hiện hành để ánh xạ các thành phần tương ứng và chỉ ra khoảng trống (Gap) so với chuẩn ngành"*.
- **Quy chuẩn Rule (`.agents/rules/quant-*.md`)**:
  - Frontmatter: `trigger: model_decision` + `description` song ngữ Việt + Anh theo ngữ nghĩa chuyên môn Quant.
  - Độ dài: ≤ 100 dòng / ≤ 6 KB; dạng mệnh lệnh kiểm chứng được (`MUST` / `NEVER`).
- **Quy chuẩn Skill (`.agents/skills/<name>/SKILL.md`)**:
  - Frontmatter: `name` (lowercase hyphenated, trùng tên thư mục) + `description` rõ *what* & *when* (song ngữ Việt + Anh).
  - Độ dài `SKILL.md`: ≤ 160 dòng; tách template sang `resources/` và công thức/ngưỡng sang `references/`.
- **Độ phủ đa lớp tài sản**: Phân biệt rõ Crypto 24/7 (365 ngày, funding rate), Equities/ETF (252 ngày, corporate actions, survivorship bias) và Futures/FX (contract rollover, margin/carry).

## 4. Kết Quả Kiểm Chứng (Exit Gate)
- `compileall`: `N/A` (Stage 0 chỉ lập plan).
- `unittest`: `N/A`.
- Xác nhận tuân thủ 100% tiêu chí Portability-First và giới hạn context budget.

## 5. Điểm Chốt Trước Khi Bắt Đầu Stage 1
1. Xác nhận phạm vi: Chạy trọn bộ 3 đợt (Stage 1 → 4 → T → D) hay dừng nghiệm thu sau Đợt 1 (Stage 1 + Stage 2)?
2. Xác nhận chế độ thực thi: **Multi-Session thủ công** (`staged-task-execution`) hay **Agent Chủ điều phối Subagent** (`plan-orchestrator`)?

## 6. Prompt Khởi Chạy Phiên Tiếp Theo (`Stage 1`)

```text
Áp dụng skill staged-task-execution. Tiếp tục thực hiện **Stage 1: Core Quant Rules — Đợt 1** cho task `docs/plans/20261129_quant-rules-and-skills/`.
Chỉ đọc `progress.md`, mục Stage 1 trong `00_plan.md` và `handoff_stage_00.md`, thực hiện đúng phạm vi Stage 1 (tạo 4 file `.agents/rules/quant-*.md` hoàn toàn project-agnostic theo chuẩn ngành), chạy Exit Gate, ghi `handoff_stage_01.md` rồi dừng lại.
```
