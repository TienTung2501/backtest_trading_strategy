---
trigger: always_on
description: "Quy chuẩn viết code, xử lý lỗi và bảo mật"
---

# Quy Chuẩn Viết Code, Xử Lý Lỗi & Bảo Mật (QuantSystem — Python 3.12)

## 1. Type Safety & Cấu Trúc Dữ Liệu

- Luôn khai báo đầy đủ type hints cho tham số hàm, giá trị trả về và thuộc tính quan trọng; ưu tiên `from __future__ import annotations` ở đầu module mới.
- Dùng `@dataclass` cho config, request/response DTO và domain entity (`BacktestConfig`, `ExecutionIntent`, `ReportContext`), kèm kiểm tra bất biến trong `__post_init__`.
- Dùng `Enum` cho các tập giá trị hữu hạn (`Timeframe`, `TradingMode`, `SignalType`, `PositionSide`) thay vì chuỗi magic string rải rác.
- Dùng `ABC` và `@abstractmethod` khi định nghĩa hợp đồng port hoặc plugin (`MarketDataPort`, `ExecutionPort`, `BaseStrategy`, `BaseReport`).

## 2. Chuẩn Tính Toán Định Lượng (Pandas / NumPy)

- **Chống Look-Ahead Bias (Bắt buộc)**:
  - `calculate_indicators(data)` chỉ được dùng thông tin đến bar hiện tại (không dùng `shift(-k)`, không dùng rolling/normalize trên toàn bộ tương lai).
  - Tôn trọng cơ chế `warmup_bars` và chế độ khớp lệnh (`next_bar_open`, `next_bar_vwap`, `on_close`) trong `BacktestEngine`.
- **Không mutate dữ liệu đầu vào**: Khi biến đổi `pd.DataFrame` truyền từ bên ngoài, tạo bản sao hoặc cột mới an toàn thay vì làm biến đổi ngầm DataFrame của caller.
- **Chuẩn thời gian & số học**:
  - Chuẩn hóa mốc thời gian về `UTC` (`datetime(..., tzinfo=timezone.utc)` / DatetimeIndex UTC).
  - Bảo vệ mọi phép chia trước mẫu số `0` hoặc `NaN`/`inf` (đặc biệt trong Sharpe, Sortino, Profit Factor, drawdown, position sizing).
- **Hiệu năng**: Ưu tiên thao tác vector hóa của `numpy`/`pandas` khi tính indicator và metric; chỉ duyệt bar-by-bar trong lõi mô phỏng khớp lệnh (`BacktestEngine`).

## 3. Xử Lý Lỗi (Error Handling)

- **Fail-fast với exception rõ ràng**: Ném `ValueError` cho giá trị/tham số không hợp lệ, `TypeError` cho sai kiểu dữ liệu, `FileNotFoundError` hoặc exception chuyên biệt khi thiếu dữ liệu/cấu hình.
- **Cấm nuốt lỗi im lặng**: Không dùng bare `except:` hoặc `except Exception: pass` làm che giấu lỗi tính toán tài chính hay sai lệch dữ liệu.
- Nếu bắt lỗi tại tầng adapter (`yfinance`, `ccxt`, I/O Parquet), phải ghi log kèm ngữ cảnh (`symbol`, `timeframe`, khoảng thời gian) và trả về/ném lỗi có thể kiểm toán.

## 4. Logging & Quan Sát Hệ Thống

- Khởi tạo logger theo module: `logger = logging.getLogger(__name__)`.
- Không dùng `print()` bên trong `quantsystem/domain/`, `quantsystem/application/`, `quantsystem/infrastructure/` hay `quantsystem/strategy/`. Việc in bảng/tóm tắt ra stdout chỉ thuộc về `quantsystem/interfaces/cli/`.
- Không ghi dữ liệu lớn (toàn bộ DataFrame) hoặc thông tin nhạy cảm vào log.

## 5. Bảo Mật & An Toàn Thực Thi

- **Không hardcode secrets**: API key, secret, webhook token hoặc thông tin tài khoản sàn (`ccxt`/broker) bắt buộc đọc từ biến môi trường (qua `os.environ` / `python-dotenv`), tuyệt đối không commit vào mã nguồn hay file YAML.
- **An toàn Live Trading**: Mọi adapter live phải mặc định `dry_run=True` và ghi nhật ký kiểm toán (`live_orders.jsonl`). Không tự động gửi lệnh thật khi thiếu cờ xác nhận rõ ràng.
- **An toàn YAML & Đường dẫn**:
  - Luôn dùng `yaml.safe_load` (tuyệt đối không dùng `yaml.load` không an toàn).
  - Dùng `pathlib.Path` khi thao tác đường dẫn file/thư mục và tránh nối chuỗi đường dẫn thô từ input người dùng chưa chuẩn hóa.

## 6. Kiểm Thử (Testing)

- Mọi thay đổi ở `domain/services`, `strategy`, `reporting`, hoặc `application/use_cases` phải đi kèm unit test tương ứng trong `tests/test_*.py` dùng `unittest.TestCase`.
- Test phải xác định (deterministic), không phụ thuộc mạng ngoài (`yfinance`/`ccxt`) — dùng mock/stub hoặc dữ liệu OHLCV tổng hợp cục bộ.
