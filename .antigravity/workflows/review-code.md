---
description: "Tự kiểm tra bug, bảo mật, hiệu năng và tuân thủ Clean Architecture trước khi commit"
---

# Workflow: Review Code Trước Khi Commit (`/review-code`)

Thực hiện lần lượt các bước sau cho toàn bộ thay đổi chưa commit (hoặc tập file được chỉ định):

## Bước 1: Thu thập phạm vi thay đổi
1. Chạy `git status --short` và `git diff` (cả staged và unstaged) để xác định danh sách file đã thêm/sửa/xóa.
2. Xác nhận không có thay đổi ngoài ý muốn trong các vùng cấm nêu tại `GEMINI.md` (`storage/candles/`, `.env*`, `quantsystem/strategy/legacy/`, `all_code*.txt`, cấu hình research cá nhân).

## Bước 2: Kiểm tra tuân thủ kiến trúc & coding standards
Đối chiếu từng file với `.antigravity/rules/architecture.md` và `.antigravity/rules/coding-standards.md`:
- **Hướng phụ thuộc Clean Architecture**:
  - `quantsystem/domain/` không import `infrastructure` hoặc `interfaces`, không chứa I/O hay `print()`.
  - `quantsystem/application/` không import `interfaces` hay phụ thuộc cứng vào adapter hạ tầng khi đã có port.
  - `quantsystem/interfaces/` không chứa logic nghiệp vụ hay tính toán chỉ số.
- **Type safety & Validation**: Đủ type hints, validate đầu vào (`__post_init__` / `ValueError` / `TypeError`), không dùng bare `except:` hay nuốt lỗi im lặng.
- **Plugin & Schema**: Strategy/Report mới đăng ký qua registry; schema báo cáo giữ tương thích ngược các khóa lõi (`run`, `summary`, `metrics`, `reports`).

## Bước 3: Kiểm tra logic định lượng, bug & hiệu năng
- **Chống Look-Ahead Bias**: Không rò rỉ dữ liệu tương lai (`shift(-k)`, normalize toàn chuỗi) trong `calculate_indicators` hoặc `generate_signals`; tôn trọng `warmup_bars` và `execution_mode`.
- **Edge cases**: Xử lý đúng DataFrame rỗng, `NaN`/`inf`, chia cho 0, múi giờ UTC, không mutate DataFrame đầu vào.
- **Hiệu năng**: Tránh vòng lặp Python không cần thiết trên Series/DataFrame lớn; ưu tiên vector hóa `numpy`/`pandas` cho indicator và metric.

## Bước 4: Kiểm tra bảo mật & an toàn vận hành
- Không hardcode secret, API key, token (`ccxt`/broker).
- Không dùng `yaml.load` không an toàn (chỉ dùng `yaml.safe_load`).
- Cơ chế `live.dry_run: true` không bị vô hiệu hóa ngoài ý muốn.

## Bước 5: Chạy kiểm chứng tự động
```powershell
.\.venv\Scripts\python.exe -m compileall -q main.py quantsystem tests
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v
```

## Bước 6: Báo cáo kết quả review
Trình bày ngắn gọn theo 4 mục:
1. **Critical (Chặn commit)**: Bug nghiêm trọng, look-ahead bias, vi phạm bảo mật/kiến trúc.
2. **Warning (Nên sửa)**: Edge case thiếu xử lý, hiệu năng chưa tối ưu, thiếu unit test.
3. **Suggestion (Tùy chọn)**: Đề xuất làm sạch hoặc tái cấu trúc nhỏ.
4. **Kết luận**: `READY TO COMMIT` hoặc `NEEDS FIXES` kèm kết quả chạy test.
