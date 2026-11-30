# Master Plan: <Tên Tác Vụ / Tính Năng>

- **Task Slug**: `<YYYYMMDD>_<task-slug>`
- **Spec / Nguồn yêu cầu**: `<đường dẫn file spec hoặc mô tả ngắn>`
- **Mục tiêu**: <1–2 câu tóm tắt kết quả cuối cùng cần đạt>
- **Ràng buộc cốt lõi**:
  - Tuân thủ Clean Architecture (`interfaces -> application -> domain`, `infrastructure -> application -> domain`).
  - Bảo toàn 100% tương thích ngược với config/strategy/test hiện có.
  - Không đụng vùng cấm trong `GEMINI.md`.

---

## 1. Architecture Mapping & Gap Analysis

| Mục yêu cầu | Layer / File hiện có | Trạng thái (`Reuse` / `Extend` / `New`) | Thay đổi dự kiến |
| :--- | :--- | :---: | :--- |
| ... | ... | ... | ... |

---

## 2. Xung Đột Tiềm Ẩn & Quyết Định Thiết Kế

1. **<Vấn đề 1>**: <Mô tả ngắn> → **Phương án chốt**: <Cách xử lý ít xâm lấn nhất>.

---

## 3. Phân Rã Theo Stage (Mỗi Stage = 1 Phiên Chat)

### Stage 1: <Ví dụ — Domain Core & Config>
- **Mục tiêu**: ...
- **Files in Scope**: `quantsystem/config/...`, `quantsystem/domain/...`
- **Public Contracts / Interfaces tạo ra**: <Tên class/method/dataclass chính>
- **Exit Gate**: `compileall` pass + test cũ pass + tạo `handoff_stage_01.md`.

### Stage 2: <Ví dụ — Strategies / Use Cases / CLI>
- **Mục tiêu**: ...
- **Files in Scope**: ...
- **Phụ thuộc đầu vào**: `handoff_stage_01.md`
- **Exit Gate**: `compileall` pass + test cũ pass + CLI đăng ký thành công + tạo `handoff_stage_02.md`.

### Stage T: Verification & Testing (Phiên Test riêng)
- **Mục tiêu**: Viết toàn bộ unit test nghiệm thu & chạy thử thực nghiệm.
- **Files in Scope**: `tests/test_*.py`
- **Acceptance Criteria**:
  1. ...
  2. ...
- **Exit Gate**: Toàn bộ `unittest discover` pass + bảng kết quả thực nghiệm trong `handoff_stage_test.md`.

### Stage D: Review & Documentation (Phiên Tài liệu riêng)
- **Mục tiêu**: Review code theo chuẩn Clean Architecture và cập nhật tài liệu hướng dẫn/kỹ thuật.
- **Files in Scope**: `docs/...`, `README.md` (nếu cần)
- **Exit Gate**: Checklist review đạt `READY TO COMMIT` + `handoff_stage_docs.md` + `progress.md` đánh dấu hoàn tất.
