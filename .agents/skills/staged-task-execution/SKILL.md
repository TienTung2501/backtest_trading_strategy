---
name: staged-task-execution
description: >-
  Use this skill whenever starting a medium/large feature, refactor, or research
  task that should be broken down into sequential single-stage sessions (Plan,
  Code slices, Testing/Verification, Documentation/Review) with file-backed
  handoff artifacts under docs/plans/<task-slug>/ to prevent context bloat while
  maintaining seamless continuity across chats.
---

# Staged Multi-Session Task Execution

Quy trình chuẩn giúp chia nhỏ mọi tác vụ phức tạp thành các **Stage độc lập, liền mạch**, thực thi **mỗi phiên chat đúng 1 Stage** để giữ context luôn gọn nhẹ, chất lượng suy luận cao và dễ kiểm soát.

---

## 1. Cấu Trúc Thư Mục Trạng Thái (`docs/plans/<task-slug>/`)

Mỗi tác vụ/nhiệm vụ sử dụng 1 thư mục duy nhất tại `docs/plans/<YYYYMMDD>_<task-slug>/`:

```text
docs/plans/<YYYYMMDD>_<task-slug>/
├── 00_plan.md              # Master Plan chi tiết (tạo ở Stage 0, chỉ cập nhật khi đổi phạm vi)
├── progress.md             # Bảng trạng thái sống + nhật ký quyết định kỹ thuật
├── handoff_stage_00.md     # Kết quả khảo sát & quyết định chốt sau Stage 0
├── handoff_stage_01.md     # Bàn giao sau Stage 1 (ví dụ: Domain & Config)
├── handoff_stage_02.md     # Bàn giao sau Stage 2 (ví dụ: Strategy / Application / CLI)
├── handoff_stage_test.md   # Kết quả unit test & chạy thực nghiệm (Stage T)
└── handoff_stage_docs.md   # Kết quả review & tài liệu hoàn thiện (Stage D)
```

> **Quy tắc kích thước**: Mỗi file `handoff_*.md` **không vượt quá 150 dòng** — chỉ chứa thông tin phiên kế tiếp thực sự cần (interface/signature, file đã sửa, quyết định chốt, rủi ro, lệnh kiểm chứng), tuyệt đối không dán lại mã nguồn dài.

---

## 2. Phân Rã Stage Chuẩn (Tách Bạch Vai Trò, Giữ Liền Mạch)

Mỗi tác vụ chuẩn được chia thành các loại Stage sau (có thể gộp/tách lát cắt Code tùy quy mô, mỗi Stage Code chạm lý tưởng **2–6 file**):

| Stage | Tên vai trò | Phạm vi cho phép | Output bắt buộc | Cấm làm trong Stage này |
| :--- | :--- | :--- | :--- | :--- |
| **Stage 0** | **Discovery & Detailed Plan** | Đọc codebase, lập Architecture Mapping & Gap Analysis, chia nhỏ các Stage & Acceptance Criteria | `00_plan.md`, `progress.md`, `handoff_stage_00.md` | **Không** sửa/tạo file code hay test |
| **Stage 1..N** | **Implementation Slice** *(Code riêng)* | Triển khai đúng 1 lát cắt liền mạch (VD: Stage 1 = Domain/Config; Stage 2 = Strategy/UseCase/CLI) | Source code + `compileall` pass + test cũ không regression + `handoff_stage_XX.md` + cập nhật `progress.md` | Không viết bộ test nghiệm thu lớn hay tài liệu dài; không nhảy sang Stage kế tiếp |
| **Stage T** | **Verification & Testing** *(Test riêng)* | Viết đầy đủ unit test nghiệm thu & edge cases, chạy full test suite, chạy thử pipeline/CLI thực tế | `tests/test_*.py` + bảng kết quả test & thực nghiệm trong `handoff_stage_test.md` + cập nhật `progress.md` | Không sửa kiến trúc ngoài phạm vi fix bug phát hiện khi test |
| **Stage D** | **Review & Documentation** *(Tài liệu riêng)* | Review tuân thủ Clean Architecture / look-ahead / security, cập nhật docs/runbook/README | Tài liệu đã cập nhật + checklist review trong `handoff_stage_docs.md` + đánh dấu `DONE` toàn bộ `progress.md` | Không thêm tính năng mới ngoài plan |

---

## 3. Quy Trình Thực Thi Cho Từng Loại Phiên

### A. Khi Bắt Đầu Tác Vụ Mới (Chạy `Stage 0 — Plan`)
1. Đọc yêu cầu/spec từ người dùng và quét có chọn lọc các file cốt lõi liên quan.
2. Tạo thư mục `docs/plans/<YYYYMMDD>_<task-slug>/`.
3. Tạo `00_plan.md` dựa theo [plan_template.md](./resources/plan_template.md):
   - Nêu rõ mục tiêu, bất biến (invariants), bảng **Architecture Mapping & Gap Analysis**, danh sách **Stage 1..N, T, D** kèm input/output/exit gate từng Stage.
4. Tạo `progress.md` dựa theo [progress_template.md](./resources/progress_template.md) với toàn bộ Stage ở trạng thái `PENDING` (riêng Stage 0 là `DONE`).
5. Tạo `handoff_stage_00.md` dựa theo [handoff_template.md](./resources/handoff_template.md), nêu rõ các câu hỏi cần người dùng duyệt (nếu có) và **Prompt khởi chạy Stage 1**.
6. **DỪNG LẠI** để người dùng duyệt Plan và mở phiên chat mới cho Stage 1.

### B. Khi Mở Phiên Mới Cho `Stage K` (Code / Test / Docs)
1. **Nạp context tối thiểu (Strict Context Budget)**:
   - Đọc `docs/plans/<task-slug>/progress.md`.
   - Đọc mục tương ứng của `Stage K` trong `00_plan.md`.
   - Đọc `handoff_stage_<K-1>.md` (chỉ đọc handoff liền trước, trừ khi `progress.md` chỉ rõ cần xem thêm handoff khác).
   - Chỉ đọc đúng các file nguồn nằm trong danh sách `Files in Scope` của `Stage K`.
2. Đánh dấu `Stage K` là `IN_PROGRESS` trong `progress.md`.
3. Thực thi trọn vẹn công việc của `Stage K` theo đúng contract đã ghi ở `00_plan.md` và `handoff` liền trước.
4. **Chạy Exit Gate bắt buộc**:
   - Nếu có sửa code hoặc test: chạy `compileall` và test liên quan (Stage Code: đảm bảo không vỡ test cũ; Stage T: chạy toàn bộ `unittest discover` + chạy thử pipeline).
   - Nếu phát hiện cần điều chỉnh thiết kế so với `00_plan.md`: ghi rõ vào mục `Decision Log` trong `progress.md` và `handoff_stage_K.md` để phiên sau nắm ngay.
5. Tạo `handoff_stage_K.md` (≤ 150 dòng) theo [handoff_template.md](./resources/handoff_template.md) và đánh dấu `Stage K` là `DONE` trong `progress.md`.
6. **Hard Stop**: Kết thúc câu trả lời bằng tóm tắt ngắn gọn + **Prompt copy-paste để mở phiên mới cho Stage kế tiếp**, sau đó **DỪNG LẠI**.

---

## 4. Quy Tắc Bàn Giao (Next-Session Prompt Contract)

Cuối mỗi phiên, luôn xuất một khối prompt ngắn gọn để người dùng mở chat mới và dán trực tiếp, theo mẫu:

```text
Áp dụng skill staged-task-execution. Tiếp tục thực hiện **Stage <K+1>: <Tên Stage>** cho task `docs/plans/<YYYYMMDD>_<task-slug>/`.
Chỉ đọc `progress.md`, mục Stage <K+1> trong `00_plan.md` và `handoff_stage_<K>.md`, thực hiện đúng phạm vi Stage <K+1>, chạy Exit Gate, ghi `handoff_stage_<K+1>.md` rồi dừng lại.
```

---

## 5. Ngoại Lệ

- **Tác vụ rất nhỏ** (sửa 1–2 file độc lập, hotfix nhanh, hỏi đáp thuần túy): Không cần tạo `docs/plans/`, xử lý trực tiếp trong 1 phiên.
- **Người dùng yêu cầu tường minh** gộp nhiều Stage trong 1 phiên (ví dụ: `"chạy luôn Stage 1 và Stage 2 trong phiên này"`): Được phép làm theo yêu cầu, nhưng vẫn phải cập nhật `progress.md` và `handoff` sau khi xong để giữ mạch cho các Stage còn lại.
