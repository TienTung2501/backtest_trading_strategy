# Báo Cáo Đầy Đủ - TrendFollowing BTC (Báo Cáo Mô-đun)

Ngày lập: 2026-04-06

## 1. Mục tiêu

- Triển khai hệ thống báo cáo mô-đun hóa (điều khiển bằng cấu hình), mở rộng được như chiến lược.
- Chạy backtest TrendFollowing trên BTC.
- Xuất đầy đủ:
  - Thông tin từng trade
  - Tổng hợp theo tháng
  - Tổng hợp theo năm
  - Tổng quan cấp quỹ/fund
  - Chất lượng execution
  - Biểu đồ equity và drawdown

## 2. Thiết kế báo cáo

### 2.1 Kiến trúc mở rộng

Kiến trúc báo cáo hiện tại (đã tối giản về 1 tầng):
- `quantsystem/reporting/base.py`
- `quantsystem/reporting/registry.py`
- `quantsystem/reporting/reports/*`
- `quantsystem/reporting/helpers/*`

Báo cáo tích hợp sẵn:
1. `strategy_run_standard`

### 2.2 Báo cáo điều khiển bằng cấu hình

Báo cáo được cấu hình trong `run.yaml` qua:
- `reporting.plugin_dirs`
- `reporting.report`
- `reporting.params`

Mỗi báo cáo có:
- `name`
- `params`

### 2.3 Tự động nạp plugin

Hệ thống tự nạp plugin từ các thư mục trong `reporting.plugin_dirs`.
Có thể thêm thư mục plugin bằng CLI:
- `--report-plugin-dir <path>`

## 3. Cấu hình và chạy backtest

Lệnh chạy:

```bash
python main.py --config run.yaml --strategy trend_following --symbol BTCUSD --timeframe 1d --start 2020-01-01 --end 2024-01-01
```

Tệp đầu ra sinh ra:
- Summary JSON
- Trades CSV
- Bộ chart visualization (`equity`, `dashboard`, `trades_dashboard`)

Lưu ý: ở phiên bản hiện tại, đầu ra được tổ chức theo thư mục run riêng trong `results/`.

## 4. Kết quả tổng quan

Thông tin chạy chiến lược:
- Strategy class: `V1ADXTrendFollowing`
- Symbol: `BTCUSD`
- Timeframe: `1d`
- Period: `2020-01-01` -> `2024-01-01`

Summary:
- `total_return`: +32.85%
- `final_capital`: 132,848.32
- `total_trades`: 11
- `win_rate`: 36.36%
- `profit_factor`: 8.12
- `max_drawdown`: -6.92%
- `sharpe_ratio`: 0.96
- `sortino_ratio`: 0.78
- `calmar_ratio`: 0.84

## 5. Fund-level report (`fund_overview`)

`fund_overview` cho thấy:
- Initial capital: 100,000
- Final capital: 132,848.32
- Total return: 32.85%
- Max drawdown: -6.92%
- Profit factor: 8.12
- Win rate: 36.36%
- Total trades: 11
- Expectancy mỗi trade: 2,995.03
- Avg bars held: 45.09

Nhận xét:
- Hệ thống có xu hướng "ít lệnh, nhưng lệnh thắng lớn".
- Profit factor rất cao nhưng win-rate thấp, phù hợp phong cách trend-following.

## 6. Trade-level report

Số trade: 11

Top 3 trade lợi nhuận cao nhất:
1. Trade #2: +30,864.85
2. Trade #11: +5,099.15
3. Trade #5: +1,436.92

Top 3 trade lợi nhuận thấp nhất:
1. Trade #4: -1,809.55
2. Trade #6: -1,320.14
3. Trade #8: -939.78

`trade_details` có đầy đủ:
- Entry/exit time
- Entry/exit signal time
- Signal-reference-fill prices
- Stop/take-profit
- `pnl`, `pnl_percent`, `r_multiple`
- `mae/mfe`
- Commission
- `bars_held`

## 7. Tổng hợp theo tháng và năm

### 7.1 Theo tháng (`monthly`)

- Số tháng có phát sinh trade: 10
- Tháng không có trade vẫn được lưu để theo dõi equity continuity

### 7.2 Theo năm (`yearly`)

- 2020: +12.22% (1 trade)
- 2021: +15.16% (4 trades)
- 2022: -0.17% (1 trade)
- 2023: +3.07% (4 trades)
- 2024: +0.00% (1 trade close at end period)

Nhận xét:
- Performance tập trung mạnh ở 2020-2021
- 2022 sideway/giảm trend làm hiệu quả suy giảm
- 2023 hồi phục nhẹ

## 8. Execution quality report

`execution_quality`:
- `trade_count`: 11
- `median_signal_to_entry_seconds`: 86,400s (1 ngày)
- `median_signal_to_exit_seconds`: 0s
- `avg_entry_slippage_cost_pct`: 0.0526%
- `avg_exit_slippage_cost_pct`: 0.0585%

Nhận xét:
- Delay entry 1 bar đúng với `execution_mode = next_bar_open`
- Slippage cost ở mức hợp lý cho model `volatility_scaled`

## 9. Biểu đồ

Đã sinh bộ biểu đồ tổng hợp:
- Equity curve + drawdown
- Performance dashboard
- Trades dashboard

Các chart đều được lưu dưới thư mục run và ghi trong `artifacts.charts` của summary JSON.

## 10. Kết luận đánh giá phương pháp

Trên giai đoạn 2020-2024 với BTCUSD 1D, TrendFollowing cho kết quả khá tốt:
- Return dương rõ ràng (+32.85%)
- Drawdown kiểm soát dưới 7%
- Profit factor cao

Tuy nhiên:
- Win-rate thấp (đặc trưng trend-following)
- PnL phụ thuộc vào một vài trade lớn

Khuyến nghị tiếp theo:
1. Chạy walk-forward / out-of-sample theo từng regime.
2. Benchmark với buy-and-hold BTC cùng giai đoạn.
3. Kiểm tra độ bền vững tham số (sensitivity test).
4. Chạy multi-asset portfolio để giảm concentration risk.
