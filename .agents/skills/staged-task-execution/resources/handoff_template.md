# Handoff — Stage <XX>: <Tên Stage>

> Giữ file này gọn **≤ 150 dòng** để phiên kế tiếp nạp context nhanh, không phình token.

## 1. Tóm Tắt Đã Hoàn Thành
- <Gạch đầu dòng ngắn gọn những gì đã làm xong trong Stage này>

## 2. Danh Sách File Đã Tạo / Sửa
- `<path/to/file.py>` (`New` / `Modified`): <Mô tả 1 dòng về class/hàm/contract mới hoặc đã đổi>

## 3. Contracts & Signatures Cho Stage Kế Tiếp
- `<ClassName.method(arg: Type) -> ReturnType>`: <Ý nghĩa, giá trị mặc định, bất biến quan trọng>

## 4. Kết Quả Kiểm Chứng (Exit Gate)
- `compileall`: `PASS` / `N/A`
- `unittest`: `<số test pass>/<tổng số>` (`PASS` / `FAIL`)
- Kiểm chứng bổ sung (CLI / benchmark / thực nghiệm): <Tóm tắt ngắn>

## 5. Lưu Ý / Sai Lệch So Với Plan (Nếu Có)
- <Ghi nhận bất kỳ điều chỉnh nhỏ nào hoặc edge case cần Stage sau lưu ý>

## 6. Prompt Khởi Chạy Phiên Tiếp Theo (`Stage <K+1>`)

```text
Áp dụng skill staged-task-execution. Tiếp tục thực hiện **Stage <K+1>: <Tên Stage kế tiếp>** cho task `docs/plans/<YYYYMMDD>_<task-slug>/`.
Chỉ đọc `progress.md`, mục Stage <K+1> trong `00_plan.md` và `handoff_stage_<XX>.md`, thực hiện đúng phạm vi Stage <K+1>, chạy Exit Gate, ghi `handoff_stage_<K+1>.md` rồi dừng lại.
```
