# QuantSystem - Nền Tảng Giao Dịch Theo Clean Architecture

QuantSystem là hệ thống nghiên cứu và vận hành chiến lược giao dịch theo kiến trúc phân lớp, tập trung vào 4 bài toán chính:
- backtest một chiến lược trên một tài sản
- backtest danh mục đa tài sản, đa leg
- paper trading theo luồng dữ liệu lịch sử/replay
- live decision cycle an toàn theo chế độ dry-run

## 1) Mục tiêu nghiệp vụ

- Chuẩn hóa quy trình từ dữ liệu đầu vào đến báo cáo đầu ra để tránh chạy thủ công rời rạc.
- Duy trì tính mở rộng: thêm strategy/report/plugin mà không phải sửa lõi hệ thống.
- Bảo đảm khả năng kiểm toán: mọi run đều có metadata, summary, trades, charts, và ghi chú run.
- Hỗ trợ phát triển lên mức enterprise-research với dữ liệu lớn và quy trình vận hành ổn định.

## 2) Khởi tạo môi trường

1. Cài Python theo phiên bản dự án yêu cầu.
2. Cài thư viện:

```bash
pip install -r requirements.txt
```

3. Cập nhật cấu hình trong [run.yaml](run.yaml) hoặc file cấu hình riêng của bạn.

## 3) Chạy nhanh

```bash
python main.py --config run.yaml
```

Không cần tạo runner riêng cho từng chiến lược.

## 4) Các chế độ chạy

- `single`: một chiến lược trên một symbol
- `portfolio`: danh mục nhiều leg với trọng số
- `paper`: mô phỏng giao dịch theo luồng paper-trading
- `live`: một vòng quyết định live (mặc định dry-run an toàn)

## 5) Các lệnh CLI thường dùng

```bash
python main.py --list-strategies
python main.py --list-reports

python main.py --config run.yaml --strategy trend_following_v0 --symbol SPY --timeframe 1d
python main.py --config run.yaml --set-param atr_period=20 --set-param atr_multiplier=2.5

python main.py --config run.yaml --report strategy_run_standard
python main.py --config run.yaml --set-report-param include_yearly=false
python main.py --config run.yaml --report-plugin-dir custom_reports

python main.py --config run_portfolio_trendfollowing_research.yaml --mode portfolio
python main.py --config run.yaml --mode paper --strategy trend_rider --symbol BTCUSD --timeframe 1d
python main.py --config run.yaml --mode live --strategy trend_rider --symbol BTCUSD --timeframe 1d --live-lookback 800

python main.py --data-status
python main.py --data-audit
python main.py --data-clean-duplicates
python main.py --data-prune-derived-from-1m

python main.py --fetch-yf --symbol BTCUSD --source-symbol BTC-USD --timeframe 1d --start 2024-01-01 --end 2024-12-31
```

## 6) Luồng nghiệp vụ khuyến nghị

1. Đồng bộ dữ liệu đầu vào theo symbol/timeframe cần nghiên cứu.
2. Kiểm tra chất lượng dữ liệu bằng `--data-status` và `--data-audit`.
3. Chạy backtest `single` để kiểm định chiến lược.
4. Chạy `portfolio` để đánh giá phân bổ, đóng góp và rủi ro danh mục.
5. Chuyển sang `paper` trước khi cân nhắc `live`.
6. Đọc kết quả trong thư mục `results/` và dùng report/charts để ra quyết định vòng tiếp theo.

## 7) Kiến trúc phân lớp

### Domain (luật nghiệp vụ lõi)
- Đường dẫn: `quantsystem/domain`
- Thành phần chính:
  - `entities`: `Signal`, `Position`, `TradeRecord`, `Timeframe`, `Order`
  - `services`: `BacktestEngine`, `BacktestResult`, `compute_metrics`, `monte_carlo_simulation`
- Quy tắc: domain không phụ thuộc infrastructure hoặc interfaces.

### Application (điều phối use case)
- Đường dẫn: `quantsystem/application`
- Thành phần chính:
  - `ports`: hợp đồng trừu tượng với hệ thống ngoài (ví dụ `MarketDataPort`)
  - `use_cases`: orchestration (`RunBacktestUseCase`, `RunPortfolioBacktestUseCase`, `RunPaperTradingUseCase`, `RunLiveTradingUseCase`, `SyncMarketDataUseCase`)
- Quy tắc: application chỉ phụ thuộc domain và ports.

### Infrastructure (adapter kỹ thuật)
- Đường dẫn: `quantsystem/infrastructure`
- Thành phần chính:
  - adapter dữ liệu (`ParquetStore`, `HistoricalDataFeed`, `YFinanceFetcher`)
  - adapter strategy registry (`StrategyRegistryAdapter`)
  - adapter thực thi (`PaperExecutionAdapter`, `DryRunLiveExecutionAdapter`)
- Quy tắc: infrastructure cài đặt các ports của application.

### Interfaces (kênh vào/ra)
- Đường dẫn: `quantsystem/interfaces`
- Thành phần chính: CLI adapter `run_cli` cho chạy single/portfolio/paper/live, fetch, status và lưu output.

## 8) Cấu trúc đầu ra

Mỗi lần chạy ghi dữ liệu vào `results/`.

Khi `output.organize_by_run: true`, mỗi run có thư mục riêng:
- `<mode>__<strategy>__<timeframe>__<report>__<start_end>__<target>__<run_id>/`

Trong mỗi thư mục run thường có:
- `*_summary.json`
- `*_trades.csv` (single/portfolio/paper)
- `*_equity.png` (equity + drawdown)
- `*_dashboard.png` (dashboard hiệu năng)
- `*_trades_dashboard.png` (dashboard phân tích lệnh)
- `README.md` (bản ghi nhớ run theo chuẩn báo cáo)

Nhật ký live dry-run mặc định:
- `results/live_orders.jsonl`

Nội dung chính của `*_summary.json`:
- metadata run (mode, symbol, strategy, giai đoạn, params)
- `summary` và `metrics`
- `reports` được sinh từ report đã chọn trong `reporting.report`
- `artifacts.charts` chứa danh sách chart đã sinh

## 9) Kiến trúc báo cáo

Hệ báo cáo theo mô hình 1 tầng tương tự strategy registry:
- hợp đồng gốc: `quantsystem/reporting/base.py`
- registry: `quantsystem/reporting/registry.py`
- báo cáo cụ thể: `quantsystem/reporting/reports/*.py`
- helper tái sử dụng: `quantsystem/reporting/helpers/*.py`

Báo cáo tích hợp sẵn hiện có:
- `strategy_run_standard`
- `portfolio_institutional_standard`

`strategy_run_standard` gồm các phần chính:
- `overview`
- `signal_timeline`
- `trade_details`
- `symbol_summary`
- `monthly` / `yearly` (có thể bật/tắt bằng params)
- `execution_quality`

`portfolio_institutional_standard` bổ sung:
- `portfolio_construction` (HHI, effective bets, tỷ trọng theo lớp tài sản)
- `portfolio_legs` (trọng số + hiệu năng từng leg)
- `portfolio_risk_review` (cờ rủi ro phân bổ)

Cách thêm báo cáo mới:
1. Tạo class kế thừa `BaseReport` trong plugin file.
2. Đăng ký qua `ReportRegistry.register(...)`.
3. Đặt `reporting.report` bằng tên report mới.

## 10) Vận hành dữ liệu

- Trạng thái dữ liệu: `python main.py --data-status`
- Kiểm toán trùng lặp: `python main.py --data-audit`
- Dọn trùng lặp: `python main.py --data-clean-duplicates`
- Dọn dữ liệu timeframe cao bị chồng với 1m: `python main.py --data-prune-derived-from-1m`
- Đồng bộ từ Yahoo Finance: dùng `--fetch-yf` với `--source-symbol`

Lưu ý dữ liệu:
- Chính sách hiện hỗ trợ incremental fetch để giảm tải và tránh ghi đè không cần thiết.
- Có thể chọn `yf_auto_adjust` trong config để xử lý dữ liệu đã điều chỉnh.

## 11) Quy ước mở rộng mã nguồn

- Entity/value object mới: đặt trong `quantsystem/domain/entities`
- Thuật toán nghiệp vụ mới: đặt trong `quantsystem/domain/services`
- Use case mới: đặt trong `quantsystem/application/use_cases`
- Tích hợp ngoài mới (exchange, DB, queue): đặt trong `quantsystem/infrastructure`
- Logic transport mới (CLI/API/UI): đặt trong `quantsystem/interfaces`

## 12) Hệ tài liệu liên quan

- Tài liệu kỹ thuật tổng thể: [docs/tai_lieu_ky_thuat_he_thong_20260406.md](docs/tai_lieu_ky_thuat_he_thong_20260406.md)
- Hướng dẫn sử dụng đầy đủ: [docs/huong_dan_su_dung_toan_bo_tinh_nang_20260406.md](docs/huong_dan_su_dung_toan_bo_tinh_nang_20260406.md)
- Mục lục tài liệu: [docs/muc_luc_tai_lieu_20260406.md](docs/muc_luc_tai_lieu_20260406.md)
- Báo cáo kiến trúc reporting 1 tầng: [docs/modular_reporting_implementation_report_20260406.md](docs/modular_reporting_implementation_report_20260406.md)
- Mẫu báo cáo chiến lược: [docs/strategy_report_template.md](docs/strategy_report_template.md)
- Mẫu plugin Python: [templates/reporting/strategy_business_standard.py](templates/reporting/strategy_business_standard.py)
- Chuẩn dữ liệu và báo cáo: [docs/data_and_reporting_standards.md](docs/data_and_reporting_standards.md)
- Runbook vận hành dữ liệu: [docs/data_operations_runbook.md](docs/data_operations_runbook.md)
- Báo cáo đánh giá backtest/portfolio: [docs/backtest_reporting_and_portfolio_report_20260404.md](docs/backtest_reporting_and_portfolio_report_20260404.md)
- Báo cáo kiểm toán trùng lặp dữ liệu: [docs/data_duplicate_audit_20260404.md](docs/data_duplicate_audit_20260404.md)
- Lộ trình paper/live trading: [docs/live_paper_trading_roadmap_20260404.md](docs/live_paper_trading_roadmap_20260404.md)
