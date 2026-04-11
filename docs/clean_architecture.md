# Bản Thiết Kế Clean Architecture

## Hướng phụ thuộc

Hướng hợp lệ:

interfaces -> application -> domain
infrastructure -> application -> domain

Hướng cấm:

- domain import infrastructure/interfaces
- application import interfaces

## Trách nhiệm từng lớp

### Miền Nghiệp Vụ (Domain)
- Thực thể nghiệp vụ cốt lõi
- Luật giao dịch và bất biến nghiệp vụ
- Engine backtest và logic tính toán chỉ số
- Không chứa I/O

### Ứng Dụng (Application)
- Điều phối use case
- Kết nối entities với domain services
- Chỉ phụ thuộc vào abstraction ports cho hệ thống ngoài

### Hạ Tầng (Infrastructure)
- Cài đặt các ports từ application
- Adapter cho file/database/exchange
- Adapter factory/registry cho strategy

### Giao Diện Tích Hợp (Interfaces)
- Bộ điều khiển CLI/API
- Parse input và định dạng output
- Chỉ gọi application use cases

## Ánh xạ hiện tại trong mã nguồn

- Domain entities: `quantsystem/domain/entities/*`
- Domain services: `quantsystem/domain/services/*`
- Application use-cases:
	- `quantsystem/application/use_cases/run_backtest.py`
	- `quantsystem/application/use_cases/run_portfolio_backtest.py`
	- `quantsystem/application/use_cases/sync_market_data.py`
- Data adapter: `quantsystem/infrastructure/market_data/parquet_feed.py`
- Adapter fetch dữ liệu ngoài: `quantsystem/infrastructure/market_data/yfinance_fetcher.py`
- Strategy adapter: `quantsystem/infrastructure/strategy/registry_adapter.py`
- CLI adapter: `quantsystem/interfaces/cli/backtest_cli.py`

## Trạng thái chuyển đổi

- Các gói tương thích cũ đã được loại bỏ sau khi hoàn tất migrate import.
- Nguồn chuẩn duy nhất hiện nằm trọn trong các lớp clean architecture nêu trên.
