---
description: "Quy trình 4 bước triển khai tính năng mới chuẩn Clean Architecture và có test kiểm chứng"
---

# Workflow: Triển Khai Tính Năng Mới (`/implement-feature`)

Áp dụng quy trình 4 bước sau khi nhận yêu cầu thêm tính năng, strategy, report, use case hoặc sửa đổi hệ thống:

## Bước 1: Phân tích yêu cầu & ngữ cảnh
1. Đọc `GEMINI.md`, `.antigravity/rules/coding-standards.md` và `.antigravity/rules/architecture.md`.
2. Xác định rõ mục tiêu nghiệp vụ, input/output, edge cases (dữ liệu rỗng, `NaN`, múi giờ UTC, look-ahead bias, tương thích ngược config/report).
3. Kiểm tra các module liên quan hiện có trong `quantsystem/` và `tests/` để tái sử dụng thay vì viết trùng lặp.
4. Nếu yêu cầu còn điểm mơ hồ ảnh hưởng kiến trúc hoặc hành vi giao dịch, hỏi làm rõ trước khi code.

## Bước 2: Lên kế hoạch sửa file
Xác định rõ từng file sẽ tạo mới hoặc chỉnh sửa theo đúng phân tầng:
- **Entity / Thuật toán lõi**: `quantsystem/domain/entities/` hoặc `quantsystem/domain/services/`
- **Port / Use Case**: `quantsystem/application/ports/` hoặc `quantsystem/application/use_cases/`
- **Adapter dữ liệu / thực thi**: `quantsystem/infrastructure/`
- **CLI / Config**: `quantsystem/interfaces/cli/` hoặc `quantsystem/config/`
- **Plugin Strategy / Report**: `quantsystem/strategy/builtin/` hoặc `quantsystem/reporting/reports/`
- **Unit Test**: `tests/test_*.py`

Trình bày ngắn gọn kế hoạch thay đổi trước khi bắt đầu sửa hàng loạt file (với task trung bình/lớn).

## Bước 3: Viết code production-ready
1. Triển khai từng tầng theo thứ tự từ trong ra ngoài (`domain` -> `application` -> `infrastructure` -> `interfaces` / `strategy` / `reporting`).
2. Tuân thủ nghiêm ngặt type hints, dataclass validation, logging qua `logging.getLogger(__name__)`, vector hóa `pandas`/`numpy`, không để lọt secret và không phá hướng phụ thuộc.
3. Giữ thay đổi gọn, đúng phạm vi, không tự ý sửa vùng cấm (`storage/candles/`, `quantsystem/strategy/legacy/`, config research cá nhân).

## Bước 4: Tự viết & chạy test kiểm chứng
1. Viết hoặc cập nhật unit test bằng `unittest.TestCase` trong `tests/` bao phủ:
   - Trường hợp chuẩn (happy path).
   - Edge cases (dữ liệu thiếu/rỗng, `NaN`, tham số biên không hợp lệ, kiểm tra không có look-ahead bias nếu liên quan strategy/engine).
   - Không phụ thuộc mạng ngoài (dùng dữ liệu tổng hợp hoặc stub/mock).
2. Chạy kiểm tra cú pháp và toàn bộ test suite:
   ```powershell
   .\.venv\Scripts\python.exe -m compileall -q main.py quantsystem tests
   .\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v
   ```
3. Chỉ kết luận hoàn tất khi toàn bộ test pass; tóm tắt ngắn gọn các file đã sửa, hành vi mới và kết quả kiểm chứng.
