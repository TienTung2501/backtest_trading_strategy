# Mẫu Báo Cáo Chiến Lược (Chuẩn Cho Một Lần Chạy)

## 1. Mục đích

Tài liệu này dùng để thiết kế báo cáo đánh giá một lần chạy chiến lược theo chuẩn thống nhất:
- Dễ đọc
- Dễ so sánh giữa các lần chạy
- Dễ truy vết từ tín hiệu đến khớp lệnh và PnL

Bạn có thể bắt đầu từ file mẫu:
- `templates/reporting/strategy_business_standard.py`

## 2. Các section nên có

1. `overview`
- strategy, symbol, timeframe, start, end
- total_return, max_drawdown, sharpe, sortino, calmar
- total_trades, win_rate, profit_factor, expectancy

2. `signal_timeline`
- trade_id
- entry_signal_time / entry_signal_price
- entry_time / entry_price
- exit_signal_time / exit_signal_price
- exit_time / exit_price
- exit_reason

3. `trade_details`
- thông tin chi tiết mỗi lệnh (SL/TP, MAE/MFE, R-multiple, commission)

4. `execution_quality`
- signal coverage
- slippage cost
- signal-to-entry / signal-to-exit delay
- thống kê theo symbol

5. `periodic_performance` (khuyến nghị)
- monthly
- yearly

## 3. Output schema đề nghị

```json
{
  "overview": {},
  "signal_timeline": [],
  "trade_details": [],
  "symbol_summary": [],
  "monthly": [],
  "yearly": [],
  "execution_quality": {}
}
```

## 4. Code template report

```python
from __future__ import annotations

from typing import Any, Dict

from quantsystem.reporting.base import BaseReport, ReportContext
from quantsystem.reporting.helpers import (
    build_execution_quality,
    build_signal_timeline,
    build_standard_sections,
    build_strategy_overview,
)


class StrategyBusinessStandardReport(BaseReport):
    report_name = "strategy_business_standard"
    default_params = {
        "include_monthly": True,
        "include_yearly": True,
        "monthly_frequency": "M",
        "yearly_frequency": "Y",
        "execution_quality_include_trade_rows": False,
    }

    def generate(self, context: ReportContext) -> Dict[str, Any]:
        result = context.result
        metrics = context.metrics

        out: Dict[str, Any] = {
            "overview": build_strategy_overview(metrics=metrics, run_metadata=context.run_metadata),
            "signal_timeline": build_signal_timeline(result.trades),
        }

        out.update(
            build_standard_sections(
                trades=result.trades,
                equity_curve=result.equity_curve,
                initial_capital=result.initial_capital,
                include_monthly=bool(self.params.get("include_monthly", True)),
                include_yearly=bool(self.params.get("include_yearly", True)),
                monthly_frequency=str(self.params.get("monthly_frequency", "M")),
                yearly_frequency=str(self.params.get("yearly_frequency", "Y")),
            )
        )

        out["execution_quality"] = build_execution_quality(
            result.trades,
            include_trade_rows=bool(self.params.get("execution_quality_include_trade_rows", False)),
        )

        return out
```

## 5. Đăng ký vào registry

```python
from quantsystem.reporting import ReportRegistry

ReportRegistry.register(
    "strategy_business_standard",
    StrategyBusinessStandardReport,
    source="plugin",
)
```

## 6. Cấu hình run.yaml

```yaml
reporting:
  plugin_dirs:
    - report_plugins
  report: strategy_business_standard
  params:
    include_monthly: true
    include_yearly: true
```

## 7. Checklist nghiệp vụ trước khi chấp nhận report

- Có đủ `overview` KPI cốt lõi
- Có `signal_timeline` để audit từ signal đến fill
- Có `trade_details` cho debug trade-level
- Có `execution_quality` để đánh giá mô phỏng
- Có `monthly` và `yearly` để xem độ ổn định theo thời gian
- Output là JSON dict, không trả về list/scalar thô

## 8. Visualization checklist (khuyến nghị)

- Có chart `equity + drawdown`
- Có performance dashboard với monthly return và rolling Sharpe
- Có trades dashboard với PnL timeline + distribution
- Các chart được lưu trong `artifacts.charts` của summary JSON
- DPI đủ để đọc trong báo cáo (`chart_dpi >= 120`)
