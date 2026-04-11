# Lộ Trình Live Và Paper Trading (2026-04-04)

## 1) Mục tiêu

Mở rộng cùng lõi chiến lược và báo cáo từ backtest sang:
- paper trading (khớp lệnh mô phỏng trên dữ liệu thị trường thời gian thực)
- live trading (khớp lệnh thật qua broker/exchange)

trong khi không phải viết lại logic chiến lược.

## 2) Nền tảng hiện có

Đã sẵn sàng:
- strategy registry và cơ chế chạy theo cấu hình
- domain entities cho signal/order/position/trade
- logic rủi ro và metrics tái sử dụng từ lõi backtest
- mode enum trong settings (`backtest`, `paper`, `live`)

Chưa hoàn thiện end-to-end:
- execution adapters (cổng khớp lệnh paper/live)
- event loop scheduler xử lý bar/tick thời gian thực
- lưu vết vòng đời trạng thái lệnh và đối soát

## 3) Kiến trúc mục tiêu

Thêm các interface (application ports):
- MarketDataStreamPort
  - subscribe(symbol, timeframe)
  - on_bar(callback)
- ExecutionPort
  - submit_order(order)
  - cancel_order(order_id)
  - get_order_status(order_id)
- PortfolioStateStorePort
  - save/load positions, orders, fills, balances
- ClockPort
  - nguồn thời gian thị trường (thật và mô phỏng)

Adapters ở lớp infrastructure:
- PaperExecutionAdapter
- ExchangeExecutionAdapter (Binance, broker APIs, ...)
- State store adapter cho Redis/Postgres
- Market feed adapter qua WebSocket

## 4) Mô hình chế độ chạy

Mở rộng CLI khuyến nghị:
- `--mode single|portfolio|paper|live`

Nhóm cấu hình:
- `paper:`
  - nguồn feed
  - mô hình fill (slippage/latency/partial fill)
  - chế độ replay hoặc stream trực tiếp
- `live:`
  - ánh xạ tài khoản broker
  - chính sách route lệnh
  - kill-switch và guardrails

## 5) Báo cáo cho paper/live

Tái sử dụng schema summary hiện có, đồng thời bổ sung block theo mode:
- `reports.execution_quality`
  - slippage thực tế, độ trễ fill, tỷ lệ bị từ chối
- `reports.risk_monitoring`
  - drawdown nội ngày, exposure theo symbol/strategy, mức giới hạn bị vi phạm
- `reports.operations`
  - số lần reconnect, khoảng feed stale, trạng thái heartbeat

Giữ `report_schema_version` và chỉ mở rộng theo hướng thêm field tương thích ngược.

## 6) Các giai đoạn triển khai

Giai đoạn 1: Paper MVP
- ingest bar thời gian thực
- engine mô phỏng order/fill
- snapshot trạng thái có persistence
- dùng cùng summary/trade reports của backtest, cộng thêm execution_quality

Giai đoạn 2: Live shadow mode
- chạy feed live song song với paper execution
- so sánh paper fills với market prints
- kiểm định risk controls và cảnh báo vận hành

Giai đoạn 3: Live có kiểm soát
- giới hạn vốn nhỏ
- kill-switch + circuit breakers
- đầy đủ audit trail và job đối soát

Giai đoạn 4: Cứng hóa production
- mô hình triển khai HA
- dashboard giám sát và runbook trực vận hành
- logging tuân thủ và retention policy

## 7) Bộ kiểm soát tối thiểu trước khi bật live

- giới hạn cứng cho vị thế/notional
- circuit breaker cho lỗ ngày và drawdown
- bảo vệ dữ liệu stale
- chống gửi lệnh trùng lặp
- bảo đảm idempotent khi gửi lệnh và đối soát
- cơ chế đóng toàn bộ vị thế khẩn cấp và tắt hệ thống

## 8) Thứ tự triển khai đề xuất

1. Định nghĩa ports mới cho streaming/execution/state.
2. Xây PaperExecutionAdapter trước.
3. Nối dây CLI/config cho paper mode.
4. Bổ sung các section báo cáo vận hành/rủi ro thực thi.
5. Thêm live adapter phía sau feature flags.
