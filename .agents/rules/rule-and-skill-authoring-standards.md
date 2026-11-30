---
trigger: model_decision
description: "Tiêu chuẩn thiết kế và kiểm duyệt khi tạo hoặc sửa Agent Rule (.agents/rules/) hay Agent Skill (.agents/skills/) — chống overfitting vào codebase hiện tại, đảm bảo chuẩn ngành, tính khả chuyển (portable, project-agnostic) và tối ưu context budget."
---

# Rule: Chống Overfitting Khi Thiết Kế Rule & Skill (Standards & Portability Gate)

Áp dụng **bắt buộc** mỗi khi tạo mới, sửa đổi hoặc review bất kỳ file nào trong `.agents/rules/` hoặc `.agents/skills/`:

## 1. Tách Rạch Ròi Hai Tầng Tri Thức
- **Tầng Dự Án (`GEMINI.md` / `AGENTS.md`)**: Lưu thông tin đặc thù của riêng repo hiện tại (cấu trúc thư mục, lệnh CLI cụ thể, tech stack, đường dẫn file, vùng cấm sửa).
- **Tầng Chuẩn Ngành (`.agents/rules/` & `.agents/skills/`)**: Lưu **nguyên tắc bất biến, chuẩn chuyên môn và quy trình phương pháp luận** có giá trị vượt ra ngoài một dự án đơn lẻ.
- **NEVER** trộn lẫn chi tiết triển khai tạm thời của repo hiện tại vào Rule/Skill chuyên môn.

## 2. Chống Overfitting Vào Codebase Hiện Tại (Zero Repo Coupling)
- **NEVER** hardcode tên package nội bộ, đường dẫn file cụ thể, tên class/hàm đặc thù, tên file config hay cờ CLI riêng của dự án hiện tại vào Rule/Skill chuyên môn.
- **NEVER** "hợp thức hóa" thiết kế chưa chuẩn của codebase hiện tại bằng cách viết Rule/Skill chiều theo nó; Rule/Skill phải đại diện cho **chuẩn mực đích (target institutional standard)** để soi chiếu và phát hiện nợ kỹ thuật (architectural gap).
- **MUST** mô tả bằng khái niệm chuẩn ngành và vai trò trừu tượng (ví dụ: *Domain Core*, *Data Store*, *Execution Simulator*, *Risk Layer*, *Test Runner*) thay vì định danh cụ thể của một repo.
- **MUST** thiết kế bước khởi đầu trong Skill theo cơ chế **Self-Discovery & Gap Check**: hướng dẫn Agent tự khảo sát codebase hiện hành, ánh xạ các thành phần tương ứng và chỉ rõ chỗ codebase hiện tại chưa đạt chuẩn.

## 3. Ngoại Lệ Có Kiểm Soát (Project-Specific Runbook)
- Chỉ được phép gắn trực tiếp vào đường dẫn/CLI của một dự án khi **người dùng yêu cầu tường minh** tạo runbook riêng cho dự án đó.
- Khi đó, **MUST** tách riêng khỏi Rule/Skill chuẩn ngành (không nhúng lẫn vào file chuẩn) và ghi rõ ở đầu file: `Scope: Project-Specific` để tránh mang nhầm sang dự án khác.

## 4. Bài Kiểm Tra Khả Chuyển (Portability Litmus Test)
Trước khi hoàn tất bất kỳ Rule hoặc Skill mới nào, **MUST** kiểm tra 4 câu hỏi sau (chỉ cần 1 câu trả lời "Không" → phải refactor lại trước khi lưu):
1. *Copy-Paste Test*: Nếu copy nguyên file này sang một dự án hoàn toàn mới (thậm chí khác framework/kiến trúc), nó vẫn đúng 100% và áp dụng được ngay chứ?
2. *Future-Proof Test*: Nếu toàn bộ codebase hiện tại bị viết lại sạch từ đầu theo chuẩn tốt hơn, Rule/Skill này có giữ nguyên giá trị không?
3. *No-Duplication Test*: Nội dung có tránh lặp lại nguyên văn các quy tắc đã nằm trong `GEMINI.md` hoặc các Rule khác không?
4. *Context Budget Test*: Rule có dùng `trigger: model_decision` (trừ khi thực sự phải `always_on`), gọn ≤ 100 dòng (≤ 6 KB); Skill có giữ `SKILL.md` ≤ 160 dòng và đẩy template/bảng chi tiết sang `resources/` hoặc `references/` không?
