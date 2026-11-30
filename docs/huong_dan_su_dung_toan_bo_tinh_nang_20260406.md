# Hướng Dẫn Sử Dụng Toàn Bộ Tính Năng QuantSystem

Cập nhật: 2026-04-06  
Đối tượng: người dùng mới, nhà nghiên cứu chiến lược, người vận hành backtest/paper/live.

## 1. Bắt đầu nhanh

### 1.1. Chuẩn bị môi trường

1. Clone source code:

```bash
git clone https://github.com/TienTung2501/backtest_trading_strategy.git
cd backtest_trading_strategy
```

2. Tạo và kích hoạt môi trường ảo Python:

```bash
python -m venv .venv
```

PowerShell (Windows):

```powershell
.\.venv\Scripts\Activate.ps1
```

3. Cài dependency:

```bash
pip install -r requirements.txt
```

4. Kiểm tra tài nguyên hệ thống:

```bash
python main.py --list-strategies
python main.py --list-reports
```

5. Kiểm tra cấu hình mặc định trong `run.yaml`.

### 1.2. Chạy nhanh một lệnh backtest

```bash
python main.py --config run.yaml
```

Kết quả được lưu vào thư mục `results/` theo cấu trúc thư mục run riêng.

## 2. Danh sách tính năng CLI

### 2.1. Khám phá tài nguyên

```bash
python main.py --list-strategies
python main.py --list-reports
```

### 2.2. Chạy single backtest

```bash
python main.py --config run.yaml --mode single --strategy trend_following --symbol SPY --timeframe 1d --start 2018-01-01 --end 2024-01-01
```

### 2.3. Ghi đè tham số chiến lược

```bash
python main.py --config run.yaml --set-param atr_period=20 --set-param atr_stop_mult=2.5
```

### 2.4. Chọn report, tham số report và chế độ báo cáo theo kỳ

```bash
python main.py --config run.yaml --report strategy_run_standard
python main.py --config run.yaml --set-report-param include_yearly=false

# Chế độ báo cáo theo kỳ (mặc định: monthly -> Full Backtest Consolidated Summary ở cuối)
python main.py --config run.yaml --report-period monthly
python main.py --config run.yaml --report-period quarterly
python main.py --config run.yaml --report-period quarterly --report-style detailed
python main.py --config run.yaml --report-period full
```

Quy ước hiển thị báo cáo theo kỳ:
- `--report-period {monthly,quarterly,full}`: mặc định là `monthly` (`YYYY-MM`), hiển thị lần lượt từng tháng hoặc từng quý (`YYYY-Q1..Q4`) **trước**, sau đó **luôn chốt bằng khối `Full Backtest Consolidated Summary`** kèm đối soát tự động (`Reconciliation: PASS`). Chọn `full` để quay về chế độ gọn chỉ hiển thị tổng toàn thời gian.
- `--report-style {table,detailed}`: mặc định là `table` (bảng gọn Mức 1); chọn `detailed` để in thêm chi tiết từng kỳ (`bars_count`, `is_partial`, `opened_trades`, `carried_open_trades`, `gross_profit`, `gross_loss`, `unrealized_pnl_delta`, `commission`).
- Thứ tự ưu tiên cấu hình: **CLI flag > `reporting.params` > `reporting.period_mode` / `period_display_style` trong YAML > mặc định (`monthly` / `table`)**.

### 2.5. Chạy portfolio

```bash
python main.py --config run_portfolio_trendfollowing_research.yaml
```

### 2.6. Chạy paper mode

```bash
python main.py --config run.yaml --mode paper --strategy trend_following --symbol BTCUSD --timeframe 1d
```

### 2.7. Chạy live mode (dry-run)

```bash
python main.py --config run.yaml --mode live --strategy trend_following --symbol BTCUSD --timeframe 1d --live-lookback 800
```

## 3. Quản trị dữ liệu thị trường

### 3.1. Kiểm tra trạng thái dữ liệu

```bash
python main.py --data-status
python main.py --data-status --symbol BTCUSD
```

### 3.2. Audit và làm sạch trùng lặp

```bash
python main.py --data-audit
python main.py --data-clean-duplicates
```

### 3.3. Prune dữ liệu cao khung từ 1m

```bash
python main.py --data-prune-derived-from-1m
```

### 3.4. Đồng bộ dữ liệu Yahoo Finance

```bash
python main.py --fetch-yf --symbol SP500_X --source-symbol ^GSPC --timeframe 1d --start 1976-01-01 --end 2026-04-06
```

Ghi đè dữ liệu có chủ đích:

```bash
python main.py --fetch-yf --symbol SP500_X --source-symbol ^GSPC --timeframe 1d --start 2018-01-01 --end 2026-04-06 --overwrite-data
```

Chọn kiểu giá điều chỉnh:

```bash
python main.py --fetch-yf --symbol SPY --source-symbol SPY --timeframe 1d --start 2010-01-01 --end 2026-01-01 --yf-auto-adjust
```

### 3.5. Quy trình fetch đầy đủ (khuyến nghị vận hành)

1. Kiểm tra trạng thái hiện có:

```bash
python main.py --data-status
```

2. Fetch bổ sung dữ liệu theo universe cần chạy:

```bash
python main.py --fetch-yf --symbol SP500_X --source-symbol ^GSPC --timeframe 1d --start 1976-01-01 --end 2026-04-06
python main.py --fetch-yf --symbol NASDAQ_X --source-symbol ^IXIC --timeframe 1d --start 1976-01-01 --end 2026-04-06
python main.py --fetch-yf --symbol GLD --source-symbol GLD --timeframe 1d --start 2004-01-01 --end 2026-04-06
```

3. Audit và làm sạch duplicate nếu cần:

```bash
python main.py --data-audit
python main.py --data-clean-duplicates
```

4. Chạy backtest sau khi dữ liệu đạt chuẩn.

## 4. Cấu hình `run.yaml`

## 4.1. Nhóm `run`

Các trường quan trọng:
- strategy, symbol, timeframe, start, end
- initial_capital
- execution_mode
- commission_rate, min_commission
- slippage_rate, slippage_model, slippage_volatility_multiplier, slippage_max_rate
- risk_per_trade, max_position_size, max_positions, max_leverage
- max_drawdown, daily_loss_limit, warmup_bars
- strategy_params

## 4.2. Nhóm `data`

- storage_dir
- yf_auto_adjust

## 4.3. Nhóm `portfolio`

- rebalance_frequency
- rebalance_cost_bps
- instances (danh sách legs)

Ví dụ một leg:

```yaml
- id: leg_sp500
  strategy: trend_following
  symbol: SP500_X
  timeframe: 1d
  weight: 0.18
```

## 4.4. Nhóm `reporting`

- plugin_dirs
- report
- period_mode (`monthly` mặc định, `quarterly`, `full`)
- period_display_style (`table` mặc định, `detailed`)
- params

Báo cáo tích hợp sẵn:
- strategy_run_standard
- portfolio_institutional_standard

## 4.5. Nhóm `output`

- results_dir
- save_summary_json
- save_trades
- save_charts
- chart_format
- chart_dpi
- organize_by_run
- write_run_readme
- print_summary

## 5. Cách đọc kết quả sau mỗi run

## 5.1. Cấu trúc thư mục

Ví dụ:

```text
results/single__trend_following__1d__strategy_run_standard__20150101_20210101__btcusd__20260406_085212/
```

## 5.2. Tệp quan trọng

- `*_summary.json`: toàn bộ metadata + metrics + reports (gồm `periodic_report` khi chạy `monthly`/`quarterly`, và thêm `leg_periods` Mức 2 cho `portfolio`).
- `*_trades.csv`: chi tiết lệnh.
- `*_periods_monthly.csv` / `*_periods_quarterly.csv`: bảng hiệu suất từng kỳ Mức 1 theo trình tự thời gian kèm dòng tổng kết `TOTAL` ở cuối (khi `period_mode != full` và bật `save_trades`).
- `*_periods_monthly_legs.csv` / `*_periods_quarterly_legs.csv`: đóng góp PnL và chỉ số giao dịch từng leg theo kỳ (Mức 2, chỉ xuất cho chế độ `portfolio`, giữ Terminal và `README.md` luôn gọn Mức 1).
- `*_equity.png`, `*_dashboard.png`, `*_trades_dashboard.png`: visualization (panel lợi nhuận trên `*_dashboard.<fmt>` tự động chuyển giữa **Monthly Returns (%)** và **Quarterly Returns (%)**, hiển thị đủ cả kỳ đầu tiên).
- `README.md`: bản investment memo tự động (trình bày từng kỳ trước $\rightarrow$ `Full Backtest Consolidated Summary` ở cuối khi ở chế độ `monthly`/`quarterly`).

## 5.3. Trường JSON cần xem trước

1. `run`: xác nhận mode, thời gian, cấu hình chi phí và report.
2. `summary`: snapshot KPI nhanh.
3. `metrics`: số liệu đầy đủ dùng cho so sánh định lượng.
4. `reports`: nội dung báo cáo nghiệp vụ theo report đã chọn.
5. `artifacts.charts`: danh sách chart được sinh.

## 6. Chạy portfolio nghiên cứu mẫu (đã chuẩn bị sẵn)

Tệp cấu hình:
- `run_portfolio_trendfollowing_research.yaml`

Lệnh chạy:

```bash
python main.py --config run_portfolio_trendfollowing_research.yaml
```

Danh mục mẫu gồm 6 leg:
- NASDAQ_X
- SP500_X
- GLD
- GC_F
- TNX
- USO

Report dùng: `portfolio_institutional_standard`.

## 7. Mở rộng plugin báo cáo

### 7.1. Tạo plugin báo cáo mới

Tạo class kế thừa `BaseReport`, implement `generate(context)`.

### 7.2. Đăng ký report

```python
ReportRegistry.register("my_custom_report", MyCustomReport, source="plugin")
```

### 7.3. Nạp plugin qua config hoặc CLI

```bash
python main.py --config run.yaml --report-plugin-dir custom_reports --report my_custom_report
```

## 8. Mở rộng chiến lược custom

### 8.1. Tạo class chiến lược mới

1. Tạo file mới trong module strategy nội bộ (ví dụ: `quantsystem/domain/strategies/my_strategy.py`).
2. Kế thừa `BaseStrategy` và implement đầy đủ các phương thức theo contract hiện tại.

### 8.2. Đăng ký strategy vào registry

Thêm strategy mới vào adapter/registry để CLI có thể gọi bằng tên.

### 8.3. Chạy thử strategy mới

```bash
python main.py --list-strategies
python main.py --config run.yaml --mode single --strategy my_strategy --symbol SPY --timeframe 1d --start 2018-01-01 --end 2024-01-01
```

### 8.4. Checklist trước khi đưa strategy vào vận hành

1. Có test tối thiểu cho signal logic.
2. Không dùng dữ liệu tương lai (lookahead-safe).
3. Có backtest out-of-sample.
4. Có report và chart kiểm định.

## 9. Mở rộng visualization

Khuyến nghị:
1. Giữ chart lõi dùng chung trong `quantsystem/reporting/visualization.py`.
2. Khi cần chart đặc thù theo report, ưu tiên bổ sung theo khả năng dữ liệu report thay vì copy toàn bộ pipeline.
3. Luôn ghi chart vào `artifacts.charts` để truy vết.

## 10. Quy trình làm việc khuyến nghị cho nhóm nghiên cứu

1. Đồng bộ dữ liệu và audit.
2. Chạy single backtest baseline.
3. Chạy portfolio backtest trên tập ứng viên đã sàng lọc.
4. So sánh bằng `metrics` và `reports`.
5. Kiểm tra chart + README của từng run.
6. Chạy test suite trước khi chốt kết quả.

## 11. Xử lý lỗi thường gặp

### 10.1. Không tìm thấy report

- Kiểm tra tên report bằng `--list-reports`.
- Kiểm tra plugin dir đã được nạp đúng chưa.

### 10.2. Không sinh chart

- Kiểm tra `output.save_charts=true`.
- Kiểm tra môi trường có matplotlib.
- Kiểm tra run có equity_curve hợp lệ.

### 10.3. Kết quả ít lệnh hoặc bất thường

- Kiểm tra timeframe và khoảng thời gian có đủ dữ liệu.
- Kiểm tra tham số chiến lược.
- Kiểm tra execution_mode và chi phí mô phỏng.

## 12. Checklist trước khi ra quyết định đầu tư

1. Đủ số lượng lệnh (không quá ít).
2. Drawdown phù hợp khẩu vị rủi ro.
3. Sharpe/Sortino/Calmar đủ tốt, không chỉ nhìn total return.
4. Kiểm tra độ nhạy tham số.
5. Có kiểm tra out-of-sample hoặc walk-forward.
6. Có benchmark so sánh công bằng cùng giai đoạn.
