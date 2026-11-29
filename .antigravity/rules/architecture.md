---
trigger: glob
globs:
  - "quantsystem/**/*"
  - "main.py"
  - "templates/**/*"
description: "Quy tắc Clean Architecture, tách tầng và hướng phụ thuộc trong QuantSystem"
---

# Kiến Trúc & Quy Tắc Tách Tầng (`quantsystem/`)

Dự án tuân thủ nghiêm ngặt **Clean Architecture** kết hợp mô hình **1-tier Plugin Registry** cho Strategy và Reporting.

## 1. Bản Đồ Tầng & Trách Nhiệm

### Tầng Interfaces — Handler / Controller (`quantsystem/interfaces/`, `main.py`)
- **Vai trò**: Điểm vào hệ thống (CLI `backtest_cli.py`, hoặc API/UI nếu mở rộng sau này).
- **Trách nhiệm**: Parse tham số dòng lệnh, nạp `RuntimeConfig` từ YAML, khởi tạo & tiêm (dependency injection) các adapter hạ tầng vào Use Case, định dạng và lưu kết quả (`results/`).
- **Ràng buộc**: Không viết thuật toán giao dịch, không tính chỉ số tài chính, không đọc trực tiếp file Parquet ngoài thông qua adapter/use case.

### Tầng Application — Service / Use Case Orchestration (`quantsystem/application/`)
- **Vai trò**: Điều phối quy trình nghiệp vụ (`use_cases/`) và định nghĩa hợp đồng giao tiếp bên ngoài (`ports/`).
- **Thành phần hiện có**:
  - `ports/`: `MarketDataPort`, `ExecutionPort`.
  - `use_cases/`: `RunBacktestUseCase`, `RunPortfolioBacktestUseCase`, `RunPaperTradingUseCase`, `RunLiveTradingUseCase`, `RunCorrelationAnalysisUseCase`, `SyncMarketDataUseCase`.
- **Ràng buộc**: Chỉ phụ thuộc vào `quantsystem.domain`, `quantsystem.config`, và `quantsystem.application.ports`. **Cấm** import `quantsystem.interfaces` hoặc gắn chặt vào adapter cụ thể nếu đã có port trừu tượng.

### Tầng Domain — Core Business Logic (`quantsystem/domain/`)
- **Vai trò**: Chứa thực thể (`entities/`) và dịch vụ nghiệp vụ lõi (`services/`): `BacktestEngine`, `BacktestResult`, `performance_metrics`, `monte_carlo`, `correlation_analysis`, `reporting`.
- **Ràng buộc**:
  - **Thuần tính toán, không I/O** (không đọc/ghi file, không gọi network, không `print()`).
  - **Cấm tuyệt đối** import từ `quantsystem.infrastructure` hoặc `quantsystem.interfaces`.

### Tầng Infrastructure — Repository / Data Access & External Adapters (`quantsystem/infrastructure/`)
- **Vai trò**: Triển khai cụ thể các `application/ports` và kết nối kỹ thuật ra thế giới bên ngoài.
- **Thành phần hiện có**:
  - `market_data/`: `ParquetStore`, `HistoricalDataFeed` (cài đặt `MarketDataPort`), `YFinanceFetcher`.
  - `execution/`: `PaperExecutionAdapter`, `DryRunLiveExecutionAdapter` (cài đặt `ExecutionPort`).
  - `strategy/`: `StrategyRegistryAdapter`.
- **Ràng buộc**: Mọi thao tác đọc/ghi `storage/candles/` phải tôn trọng chuẩn phân vùng theo năm, chống trùng lặp timestamp và cập nhật `metadata.json`.

## 2. Hướng Phụ Thuộc Hợp Lệ

```text
interfaces     ──► application ──► domain
infrastructure ──► application ──► domain
```

Mọi import đi ngược chiều (ví dụ `domain -> infrastructure`, `domain -> interfaces`, `application -> interfaces`) đều là **vi phạm kiến trúc** và phải bị từ chối khi review.

## 3. Quy Tắc Mở Rộng Plugin (Không Sửa Lõi)

### Chiến lược (`quantsystem/strategy/`)
- Chiến lược mới đặt tại `quantsystem/strategy/builtin/`, kế thừa `BaseStrategy`, cài đặt `calculate_indicators(data)` và `generate_signals(data, idx)`, sau đó đăng ký qua `StrategyRegistry`.
- Không thêm logic đặc thù của một chiến lược đơn lẻ vào `BacktestEngine`.
- Không thêm code mới vào `quantsystem/strategy/legacy/`.

### Báo cáo (`quantsystem/reporting/` & `templates/reporting/`)
- Báo cáo mới kế thừa `BaseReport`, nhận `ReportContext`, trả về `Dict[str, Any]` có thể serialize JSON, và đăng ký qua `ReportRegistry`.
- Tái sử dụng các khối trong `quantsystem/reporting/helpers/sections.py`.
- **Giữ tương thích ngược schema đầu ra**: Không xóa hoặc đổi tên các khóa lõi (`run`, `summary`, `metrics`, `reports`); chỉ bổ sung field mới theo namespace rõ ràng.
