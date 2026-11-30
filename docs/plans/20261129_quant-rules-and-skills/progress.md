# Progress Tracker: Bộ Quant Trading Rules & Skills Chuẩn Ngành (Portable)

- **Task Folder**: `docs/plans/20261129_quant-rules-and-skills/`
- **Master Plan**: [00_plan.md](./00_plan.md)
- **Trạng thái tổng thể**: `DONE`

## 1. Bảng Tiến Độ Các Stage

| Stage | Nội dung | Trạng thái | Handoff Artifact | Cập nhật cuối |
| :--- | :--- | :---: | :--- | :--- |
| Stage 0 | Discovery & Detailed Plan (Updated: Portability-First) | `DONE` | [handoff_stage_00.md](./handoff_stage_00.md) | 2026-11-29 |
| Stage 1 | Core Quant Rules — Đợt 1 (4 Rules chống sai lệch) | `DONE` | [handoff_stage_01.md](./handoff_stage_01.md) | 2026-11-29 |
| Stage 2 | Core Research & Audit Skills — Đợt 1 (3 Skills sống còn) | `DONE` | [handoff_stage_02.md](./handoff_stage_02.md) | 2026-11-29 |
| Stage 3 | Governance Rules (3) & Portfolio/Risk Skills (3) — Đợt 2 | `DONE` | [handoff_stage_03.md](./handoff_stage_03.md) | 2026-11-29 |
| Stage 4 | Data, Regime, Signal & Live Ops Skills (5) — Đợt 3 | `DONE` | [handoff_stage_04.md](./handoff_stage_04.md) | 2026-11-29 |
| Stage T | Verification, Budget & Portability Testing | `DONE` | [handoff_stage_test.md](./handoff_stage_test.md) | 2026-11-29 |
| Stage D | Review & Documentation (kèm hướng dẫn migrate sang dự án mới) | `DONE` | [handoff_stage_docs.md](./handoff_stage_docs.md) | 2026-11-29 |

## 2. Nhật Ký Quyết Định Kỹ Thuật (Decision Log)

- **[Stage 0 — Rev 2 (Người dùng yêu cầu)]**: **100% Project-Agnostic & Portable (Zero Repo Coupling)**. Tuyệt đối KHÔNG neo vào tên file, tên class hay cờ CLI của `QuantSystem`. Toàn bộ 7 Rules và 11 Skills viết theo chuẩn ngành Quantitative Trading độc lập, dùng được cho mọi hệ thống Quant (kể cả khi viết lại hệ thống mới chuẩn hơn sau này). Bổ sung **Portability Assertion** vào Stage T để tự động chặn rò rỉ tham chiếu repo cũ.
- **[Stage 0 — Meta-Rule]**: Đã ban hành `.agents/rules/rule-and-skill-authoring-standards.md` để khóa cứng tiêu chuẩn chống overfitting cho mọi Rule/Skill tạo mới từ Stage 1 trở đi và cho các dự án về sau.
- **[Stage 0]**: Toàn bộ 7 Quant Rules dùng `trigger: model_decision` (không dùng `always_on`) để bảo vệ ngân sách context 20,000 tokens.
- **[Stage 0]**: Áp dụng Progressive Disclosure cho 11 Quant Skills: `SKILL.md` giữ gọn ≤ 160 dòng; template đưa vào `resources/`, bảng công thức/ngưỡng red flags đưa vào `references/`.
- **[Stage 0]**: Nội dung tiếng Việt giữ nguyên thuật ngữ Quant quốc tế; YAML `description` kết hợp từ khóa song ngữ Việt + Anh; công thức/ngưỡng phân biệt rõ các lớp tài sản (Crypto 24/7, Equities/ETF, Futures/FX).
- **[Stage D]**: Hoàn tất Independent Review + áp dụng 5/5 Review Fixes trên 6 file Skills/References, tạo `docs/quant_rules_and_skills_guide.md` (28/28 relative links hợp lệ), kiểm chứng lại `compileall` & `unittest` (60/60 PASS). Review Verdict = `READY TO COMMIT`.

## 3. Vấn Đề Mở / Rủi Ro Cần Theo Dõi

- Không có vấn đề mở (`None`). Toàn bộ Master Plan đã hoàn tất (`DONE`) và sẵn sàng commit / tái sử dụng đa dự án theo hướng dẫn tại `docs/quant_rules_and_skills_guide.md`.
