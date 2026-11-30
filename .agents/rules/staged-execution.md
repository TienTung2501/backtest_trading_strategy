---
trigger: model_decision
description: "Bắt buộc chia nhỏ tác vụ lớn thành từng Stage độc lập qua nhiều phiên chat (Plan / Code / Test / Docs) và lưu handoff tại docs/plans/<task-slug>/ để chống phình context."
---

# Rule: Staged Multi-Session Execution (Chống Phình Context)

Áp dụng cho mọi yêu cầu mới có từ **2 tầng kiến trúc trở lên**, thêm tính năng/chiến lược mới, hoặc yêu cầu đầy đủ Plan + Code + Test + Tài liệu:

1. **Một phiên chat = Một Stage duy nhất**:
   - Không chạy gộp `Plan -> Code -> Test -> Docs` trong cùng một phiên chat trừ khi người dùng chỉ định rõ ràng (`"làm hết trong 1 phiên"`).
   - Luôn tách riêng phiên **lập Plan**, phiên **viết Code** (có thể tách nhỏ theo tầng nếu > 5 file), phiên **viết Test & chạy thực nghiệm**, và phiên **Review & viết Tài liệu**.
2. **Bắt buộc lưu Output & Handoff ra file**:
   - Mọi trạng thái liên phiên lưu tại `docs/plans/<task-slug>/` gồm `00_plan.md`, `progress.md` và `handoff_stage_XX.md` (gọn ≤ 150 dòng).
   - Không dựa vào lịch sử chat cũ để duy trì ngữ cảnh giữa các Stage.
3. **Nạp context tối thiểu khi mở phiên tiếp theo**:
   - Phiên mới chỉ đọc `progress.md`, phần mục tiêu của Stage hiện tại trong `00_plan.md`, file `handoff` liền trước và đúng các file nguồn thuộc phạm vi Stage đó.
4. **Hard Stop Gate cuối mỗi Stage**:
   - Hoàn thành Exit Gate của Stage (cập nhật `progress.md`, tạo `handoff_stage_XX.md`, chạy `compileall` / test liên quan nếu có sửa code).
   - Trình bày tóm tắt output + **prompt copy-paste ngắn gọn** để bắt đầu Stage kế tiếp ở phiên chat mới, sau đó **dừng lại**.
5. **Quy trình & Template chuẩn**: Kích hoạt skill `staged-task-execution` (`.agents/skills/staged-task-execution/SKILL.md`).
