# Tài Liệu Kỹ Thuật Hệ Thống QuantSystem

Cập nhật: 2026-04-06  
Phạm vi: kiến trúc, luồng xử lý, mô hình dữ liệu, engine backtest, reporting, visualization, dữ liệu thị trường và mở rộng hệ thống.

## 1. Mục tiêu hệ thống

QuantSystem là nền tảng nghiên cứu và vận hành giao dịch theo hướng Clean Architecture, tập trung vào:
- Backtest chiến lược đơn lẻ (single).
- Backtest danh mục đa tài sản (portfolio).
- Mô phỏng paper trading có lưu execution receipts.
- Chạy một chu kỳ quyết định live theo chế độ dry-run an toàn.
- Quản trị dữ liệu nến theo chuẩn lưu trữ partition.
- Tạo báo cáo và visualization phục vụ đánh giá nghiệp vụ.

## 2. Kiến trúc tổng thể

### 2.1. Các lớp chính

1. Domain (`quantsystem/domain`)
- Chứa luật nghiệp vụ cốt lõi, không phụ thuộc hạ tầng.
- Thành phần tiêu biểu:
  - Entities: Signal, Position, TradeRecord, Timeframe.
  - Services: BacktestEngine, BacktestResult, performance_metrics.

2. Application (`quantsystem/application`)
- Chứa use case và port (hợp đồng giao tiếp).
- Điều phối nghiệp vụ giữa Domain và Infrastructure.
- Use case tiêu biểu:
  - RunBacktestUseCase
  - RunPortfolioBacktestUseCase
  - RunPaperTradingUseCase
  - RunLiveTradingUseCase
  - SyncMarketDataUseCase

3. Infrastructure (`quantsystem/infrastructure`)
- Cài đặt các adapter cụ thể:
  - Dữ liệu: ParquetStore, HistoricalDataFeed, YFinanceFetcher.
  - Registry chiến lược: StrategyRegistryAdapter.
  - Thực thi: PaperExecutionAdapter, DryRunLiveExecutionAdapter.

4. Interfaces (`quantsystem/interfaces`)
- Đầu vào/đầu ra hệ thống qua CLI.
- Tệp chính: `quantsystem/interfaces/cli/backtest_cli.py`.

5. Reporting (`quantsystem/reporting`)
- Cơ chế báo cáo một tầng theo kiểu strategy registry.
- Gồm:
  - Contract: base.py
  - Registry: registry.py
  - Built-in reports: reports/*.py
  - Helpers: helpers/*.py
  - Visualization pipeline: visualization.py

### 2.2. Nguyên tắc phụ thuộc

- Domain không phụ thuộc Application/Infrastructure/Interfaces.
- Application chỉ phụ thuộc Domain + Port.
- Infrastructure triển khai Port.
- Interfaces chỉ orchestration, không nhúng nghiệp vụ lõi.

## 3. Luồng chạy theo mode

### 3.1. Single mode

1. CLI parse config + overrides.
2. Tạo BacktestRunRequest.
3. Use case tải dữ liệu, khởi tạo strategy, chạy BacktestEngine.
4. Tính metrics.
5. Chạy report đã chọn.
6. Ghi artifacts: summary, trades CSV, charts, README nghiệp vụ.

### 3.2. Portfolio mode

1. Chuẩn hóa trọng số legs.
2. Chạy single backtest cho từng leg.
3. Ghép equity portfolio theo ma trận lợi suất, có drift weight và tái cân bằng theo tần suất cấu hình.
4. Áp phí tái cân bằng qua `rebalance_cost_bps`.
5. Tạo báo cáo portfolio + artifacts.

### 3.3. Paper mode

- Chạy backtest như nguồn tín hiệu.
- Mô phỏng execution qua `PaperExecutionAdapter`.
- Lưu execution summary và receipts.

### 3.4. Live mode

- Tải dữ liệu lookback.
- Sinh tín hiệu mới nhất.
- Gửi intent đến `DryRunLiveExecutionAdapter`.
- Lưu trạng thái và receipt theo chế độ dry-run.

## 4. Engine backtest

### 4.1. Execution mode

Hỗ trợ 3 chế độ:
- `next_bar_open` (mặc định): tín hiệu tại bar i, khớp tại open bar i+1.
- `next_bar_vwap`: khớp tại giá đại diện bar kế tiếp (xấp xỉ từ HLC).
- `on_close`: khớp tại close cùng bar tín hiệu.

### 4.2. Mô hình chi phí

- Commission:
  - `commission_rate`
  - `min_commission` (sàn phí mỗi lệnh)
- Slippage:
  - `slippage_model`: `fixed` hoặc `volatility_scaled`
  - `slippage_rate`
  - `slippage_volatility_multiplier`
  - `slippage_max_rate`

### 4.3. Kiểm soát rủi ro

- `max_positions`
- `max_leverage`
- `max_drawdown`
- `daily_loss_limit`
- `risk_per_trade`
- `max_position_size`

### 4.4. Dấu vết execution trong TradeRecord

TradeRecord hiện lưu đầy đủ chuỗi thông tin audit:
- entry signal time/price/reference
- fill entry time/price
- exit signal time/price/reference
- fill exit time/price
- execution mode
- position id

## 5. Dữ liệu thị trường

### 5.1. Cấu trúc lưu trữ

- `storage/candles/<SYMBOL>/<TIMEFRAME>/<YEAR>.parquet`
- Metadata global: `storage/candles/metadata.json`
- Metadata theo symbol: `storage/candles/<SYMBOL>/metadata.json`

### 5.2. Nghiệp vụ đồng bộ dữ liệu

- Hỗ trợ incremental theo khoảng thiếu đầu/cuối.
- Hỗ trợ overwrite có chủ đích (`--overwrite-data`).
- Hỗ trợ `yf_auto_adjust` để xử lý dữ liệu điều chỉnh từ Yahoo Finance.

### 5.3. Kiểm tra và bảo trì dữ liệu

- `--data-status`
- `--data-audit`
- `--data-clean-duplicates`
- `--data-prune-derived-from-1m`

## 6. Reporting framework

### 6.1. Mô hình một tầng

Report được chọn bởi:
- `reporting.report`
- `reporting.params`
- `reporting.plugin_dirs`

Không còn tầng module/profile/service như thiết kế cũ.

### 6.2. Built-in reports

1. `strategy_run_standard`
- Overview, signal timeline, trade details, symbol summary, monthly/yearly, execution quality.

2. `portfolio_institutional_standard`
- Bổ sung phần portfolio:
  - `portfolio_construction`
  - `portfolio_legs`
  - `portfolio_risk_review`

### 6.3. Truyền ngữ cảnh nâng cao

`ReportContext` gồm:
- mode
- result
- metrics
- run_metadata
- extras

Portfolio report dùng `extras.portfolio_legs` để phân tích đóng góp và cấu trúc phân bổ.

## 7. Visualization pipeline

### 7.1. Artifacts mặc định

- `*_equity.<fmt>`: equity + drawdown.
- `*_dashboard.<fmt>`: hiệu suất tổng hợp.
- `*_trades_dashboard.<fmt>`: phân tích lệnh.

### 7.2. Chất lượng hiển thị

- Trục thời gian dùng date locator/formatter gọn.
- Hỗ trợ định dạng: png, svg, pdf.
- Tùy chọn DPI qua `output.chart_dpi`.

## 8. Tổ chức kết quả đầu ra

### 8.1. Thư mục theo run

Khi `output.organize_by_run: true`, mỗi run vào một thư mục:
- `<mode>__<strategy>__<timeframe>__<report>__<start_end>__<target>__<run_id>/`

### 8.2. Nội dung mỗi run

- Summary JSON.
- Trades CSV.
- Charts.
- `README.md` tự động (investment memo).

### 8.3. README tự động

README trong mỗi run tổng hợp:
- KPI snapshot.
- Period diagnostics.
- Execution quality.
- Institutional risk notes.
- Suggested next checks.

## 9. Cấu hình runtime

### 9.1. Tệp cấu hình chính

- `run.yaml` cho chạy mặc định.
- Có thể dùng tệp cấu hình riêng cho từng chiến dịch (ví dụ portfolio research).

### 9.2. Các nhóm config quan trọng

- `run`: thông số chiến lược và chi phí.
- `data`: nguồn và policy dữ liệu.
- `portfolio`: legs + tái cân bằng.
- `reporting`: report name + params + plugin dirs.
- `output`: nơi lưu artifacts + chart + tổ chức thư mục.
- `paper`, `live`: cấu hình mode tương ứng.

## 10. Chất lượng và kiểm thử

- Hệ thống có test cho:
  - execution timing.
  - metrics annualization.
  - reporting registry/plugin.
  - visualization artifacts.
  - portfolio institutional report.

Khuyến nghị vận hành:
- Chạy full test suite trước mỗi thay đổi lớn.
- Luôn lưu kết quả theo run riêng để audit dễ dàng.

## 11. Hạn chế hiện tại

- Chưa mô phỏng microstructure mức sâu (order book, impact, partial fill).
- Portfolio là mô hình tổng hợp từ legs độc lập, chưa phải unified ledger cấp quỹ.
- Chưa có nền tảng dữ liệu phân tán quy mô rất lớn.

## 12. Định hướng nâng cấp

1. Walk-forward và leakage regression harness chuẩn hóa.
2. Benchmark framework và attribution mở rộng.
3. Mô hình slippage theo thanh khoản nâng cao.
4. Chuẩn hóa schema báo cáo kèm validate tự động.

## 13. Onboarding kỹ thuật end-to-end

Mục này tóm tắt chuỗi thao tác kỹ thuật đầy đủ để triển khai hệ thống từ đầu và chạy toàn bộ tính năng cốt lõi.

### 13.1. Clone và cài môi trường

```bash
git clone https://github.com/TienTung2501/backtest_trading_strategy.git
cd backtest_trading_strategy
python -m venv .venv
pip install -r requirements.txt
```

PowerShell (Windows):

```powershell
.\.venv\Scripts\Activate.ps1
```

### 13.2. Xác thực hệ thống sau cài đặt

```bash
python main.py --list-strategies
python main.py --list-reports
python main.py --data-status
```

### 13.3. Chuỗi chạy đầy đủ tính năng

1. Fetch dữ liệu:
- `python main.py --fetch-yf ...`

2. Kiểm tra dữ liệu:
- `python main.py --data-audit`
- `python main.py --data-clean-duplicates` (khi cần)

3. Chạy single backtest:
- `python main.py --config run.yaml --mode single ...`

4. Chạy portfolio backtest:
- `python main.py --config run_portfolio_trendfollowing_research.yaml`

5. Chạy paper mode:
- `python main.py --config run.yaml --mode paper ...`

6. Chạy live dry-run:
- `python main.py --config run.yaml --mode live ...`

7. Kiểm tra artifacts:
- `*_summary.json`, `*_trades.csv`, chart files, `README.md` per run

### 13.4. Mở rộng toàn hệ thống

1. Thêm custom strategy vào strategy registry.
2. Thêm custom report plugin vào report registry.
3. Bổ sung test tương ứng trước khi dùng trong nghiên cứu/vận hành.

Ghi chú: chi tiết lệnh và workflow thực hành được mô tả đầy đủ trong tài liệu người dùng:
- `docs/huong_dan_su_dung_toan_bo_tinh_nang_20260406.md`
