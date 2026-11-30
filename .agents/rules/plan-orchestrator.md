---
trigger: model_decision
description: "Điều phối thực thi Master Plan nhiều Stage bằng mô hình Agent Chủ (Thin Orchestrator) giao từng Stage cho Subagent độc lập để giữ context chính luôn sạch và tái sử dụng hệ thống handoff tại docs/plans/<task-slug>/."
---

# Rule: Plan Orchestrator (Thin Master + Stage Subagents)

Áp dụng khi người dùng yêu cầu thực thi một Master Plan nhiều Stage (`docs/plans/<task-slug>/`) trong **1 phiên chat duy nhất** theo cơ chế **Agent Chủ giao việc cho các Subagent**, thay vì mở từng phiên chat thủ công:

1. **Quan hệ với `staged-execution.md`**:
   - Dùng chung toàn bộ cấu trúc trạng thái trên đĩa tại `docs/plans/<task-slug>/` (`00_plan.md`, `progress.md`, `handoff_stage_XX.md`).
   - Khi chế độ Orchestrator được kích hoạt bởi người dùng, cơ chế **cách ly mỗi Stage vào 1 Subagent riêng** thay thế cho việc dừng bắt người dùng mở phiên chat mới giữa các Stage, nhưng vẫn giữ nguyên tính tách bạch vai trò (`Plan` / `Code` / `Test` / `Docs`) và Exit Gate của từng Stage.
2. **Agent Chủ giữ context mỏng (Thin Orchestrator)**:
   - Không tự đọc mã nguồn dài, không tự sửa code/test hàng loạt và không chạy full test suite trực tiếp trong context chính.
   - Chỉ đọc `progress.md`, `00_plan.md` và các file `handoff_stage_XX.md` (≤ 150 dòng) để ra quyết định điều phối.
3. **1 Stage = 1 Subagent sạch + Báo cáo nén (≤ 20 dòng)**:
   - Giao từng Stage cho Subagent đúng vai trò (`research` chỉ đọc, `stage-coder`, `stage-tester`, `stage-docs`) với `EnableSubagentTools=False`.
   - Bắt buộc yêu cầu Subagent ghi chi tiết vào `handoff_stage_XX.md` và chỉ trả về bản báo cáo nén ≤ 20 dòng (không dán diff hay log test dài vào context Agent Chủ).
4. **An toàn đồng thời & Escalation**:
   - Các Stage ghi file phụ thuộc nhau chạy tuần tự trên `Workspace="inherit"`; chỉ chạy song song cho tác vụ chỉ đọc hoặc workspace tách biệt.
   - Dừng xin duyệt người dùng sau Stage 0 (Plan) và dừng escalate nếu một Stage fail Exit Gate quá **2 vòng retry** hoặc chạm vùng cấm trong `GEMINI.md`.
5. **Hướng dẫn & Template chi tiết**: Luôn đọc và làm theo skill `plan-orchestrator` (`.agents/skills/plan-orchestrator/SKILL.md`) trước khi bắt đầu điều phối.
