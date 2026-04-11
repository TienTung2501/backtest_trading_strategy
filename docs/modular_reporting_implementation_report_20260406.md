# Báo Cáo Refactor Reporting (Đơn Giản Hóa Về 1 Tầng)

Ngày cập nhật: 2026-04-06

## 1. Mục tiêu refactor

Refactor hệ thống reporting về đúng tinh thần strategy registry:
- Chỉ chọn 1 report name + params
- Bỏ các tầng ghép module/profile/service không cần thiết
- Giữ khả năng mở rộng qua plugin cho người dùng
- Hỗ trợ helper tái sử dụng cho phần code lặp lại

## 2. Kiến trúc mới

Cấu trúc reporting sau refactor:

- `quantsystem/reporting/base.py`
  - `ReportContext`
  - `BaseReport`
- `quantsystem/reporting/registry.py`
  - `ReportRegistry`
  - `register`, `create`, `run`, `load_plugin_dirs`
- `quantsystem/reporting/reports/`
  - Nơi đặt các report cụ thể
- `quantsystem/reporting/helpers/`
  - Nơi đặt helper tái sử dụng

Đã loại bỏ:
- Tầng `service.py`
- Tầng `profile_*`
- Tầng `modules/*`

## 3. Cách cấu hình (chỉ 1 input report)

`run.yaml`:

```yaml
reporting:
  plugin_dirs:
    - report_plugins
  report: strategy_run_standard
  params:
    execution_quality_include_trade_rows: false
```

Ý nghĩa:
- `report`: tên report cần chạy
- `params`: tham số cho report đó

## 4. Báo cáo tích hợp sẵn mặc định

Báo cáo tích hợp sẵn hiện tại:
- `strategy_run_standard`

Report này phục vụ nghiệp vụ đánh giá một chiến lược và trả về:
- `overview`
- `signal_timeline`
- `trade_details`
- `symbol_summary`
- `monthly` (có thể tắt)
- `yearly` (có thể tắt)
- `execution_quality`

## 5. Mở rộng report cho người dùng

Người dùng tự viết report riêng trong plugin file:

```python
from quantsystem.reporting.base import BaseReport, ReportContext
from quantsystem.reporting import ReportRegistry

class MyCustomReport(BaseReport):
    report_name = "my_custom_report"

    def generate(self, context: ReportContext):
        return {
            "overview": {
                "strategy": context.run_metadata.get("strategy"),
                "total_trades": context.metrics.get("total_trades", 0),
            }
        }

ReportRegistry.register("my_custom_report", MyCustomReport, source="plugin")
```

Sau đó cấu hình:

```yaml
reporting:
  plugin_dirs:
    - report_plugins
  report: my_custom_report
```

## 6. CLI liên quan

- `python main.py --list-reports`
- `python main.py --report strategy_run_standard`
- `python main.py --set-report-param include_yearly=false`
- `python main.py --report-plugin-dir custom_reports`

## 7. Kết quả refactor

- Luồng report đã ngắn gọn và dễ hiểu hơn
- Giảm coupling, bỏ logic ghép module rườm rà
- Vẫn mở rộng được qua registry/plugin
- Dễ onboarding cho người dùng tự viết report phân tích chiến lược

## 8. Trực quan hóa chuyên nghiệp

Hệ thống đã bổ sung pipeline trực quan hóa riêng:
- `quantsystem/reporting/visualization.py`

Mỗi lần run (`save_charts=true`) sẽ sinh:
- `*_equity.<fmt>`: equity + drawdown
- `*_dashboard.<fmt>`: performance dashboard (equity, drawdown, monthly return, rolling Sharpe)
- `*_trades_dashboard.<fmt>`: trade analytics (timeline, histogram, cumulative PnL, win/loss)

Artifact charts được ghi vào summary JSON tại:
- `artifacts.charts`

Cấu hình đầu ra liên quan:
- `output.save_charts`
- `output.chart_format`
- `output.chart_dpi`
