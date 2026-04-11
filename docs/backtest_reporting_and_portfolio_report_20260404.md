# Báo Cáo Backtest Và Đánh Giá Danh Mục (2026-04-04)

## 1) Tóm tắt điều hành

Hệ thống hiện ở trạng thái tốt cho vận hành backtest theo phong cách enterprise:
- có một điểm vào chạy duy nhất
- onboarding chiến lược theo strategy registry
- hỗ trợ cả chế độ single và portfolio
- payload báo cáo chi tiết với marker schema ổn định
- có lệnh audit/dọn dữ liệu trùng lặp

Trạng thái từ kiểm tra runtime:
- chạy backtest single: PASS
- chạy backtest portfolio: PASS
- audit trùng lặp dữ liệu: PASS, không có nhóm trùng

## 2) Một output backtest đại diện cho điều gì

Mỗi output run thể hiện đầy đủ tiến trình backtest cho phạm vi chạy đã chọn:
- phạm vi = một chiến lược + một symbol + một timeframe (single mode)
- phạm vi = nhiều leg có trọng số (portfolio mode)

Tệp output là `*_summary.json`, bao gồm:
- `run`: metadata và tham số thực thi
- `summary`: nhóm KPI tổng quan dễ đọc cho người vận hành
- `metrics`: bộ KPI số phục vụ phân tích máy
- `reports`: các lát cắt phân tích có cấu trúc
- `trades`: danh sách toàn bộ giao dịch của run

Kết luận: output vừa phản ánh toàn bộ quá trình, vừa có góc nhìn theo chu kỳ.
Nó luôn chứa danh sách giao dịch đầy đủ, metrics đầy đủ và breakdown theo tháng/năm.

## 3) Tính năng báo cáo hiện có

Các khối báo cáo đã triển khai:
- `reports.trade_details`
  - SL/TP theo từng lệnh, R multiple, RR net, MAE, MFE, lý do thoát, số bar nắm giữ
- `reports.symbol_summary`
  - thống kê theo symbol (số lệnh, win rate, pnl, profit factor)
- `reports.monthly`
  - chỉ số equity và giao dịch theo tháng
- `reports.yearly`
  - chỉ số equity và giao dịch theo năm

Hỗ trợ tiến hóa schema:
- `report_schema_version` đã nằm ở root payload.
- Có thể bổ sung report block mới mà không làm vỡ consumer cũ.

## 4) Mức sẵn sàng cho báo cáo tùy biến

Đánh giá: sẵn sàng ở mức một phần.

Lý do đã sẵn sàng:
- luồng tạo báo cáo tập trung và có thể lắp ghép
- cấu trúc top-level output đã ổn định
- single và portfolio dùng chung cùng một đường dựng báo cáo

Khoảng trống để đạt mức enterprise đầy đủ:
- profile báo cáo chọn được theo nhu cầu (nhẹ/đầy đủ/rủi ro/attribution)
- registry báo cáo dạng plugin theo mode và họ chiến lược
- tài liệu hợp đồng schema báo cáo tường minh (JSON schema)
- ID section có tính xác định và chính sách tương thích ngược chặt chẽ

## 5) Mô hình onboarding chiến lược

Luồng onboarding hiện tại:
1. Thêm module class chiến lược mới.
2. Đăng ký vào strategy registry (`StrategyRegistry.register(...)`).
3. Chạy từ `main.py` qua `--strategy` hoặc cấu hình.

Không còn cần runner riêng cho từng chiến lược.
Điều này xử lý trực tiếp điểm nghẽn của kiến trúc trước refactor.

## 6) Đánh giá năng lực portfolio

Mô hình portfolio hiện tại hỗ trợ:
- nhiều leg
- mỗi leg có strategy/symbol/timeframe/params riêng
- phân bổ vốn theo trọng số giữa các leg
- output hợp nhất equity/trades/metrics cấp danh mục

Đã đáp ứng các kịch bản như:
- strategy A trên symbol X @ 1d
- strategy A trên symbol Y @ 1h
- strategy B trên symbol Z @ 1d

Giới hạn thiết kế hiện tại (đã biết):
- phân bổ vốn theo weight từng leg dạng danh sách phẳng, chưa phải cây strategy -> assets.
- cấu hình risk/cost chủ yếu ở mức toàn run portfolio, chưa có policy rủi ro riêng theo từng leg.

## 7) Đánh giá trùng lặp và độ phủ dữ liệu

Kết quả audit trên kho dữ liệu hiện tại:
- số nhóm trùng: 0
- timestamp trùng trong cùng file: 0
- timestamp trùng giữa các file năm: 0

Do đó, BTC 1d dải 2014-2026 không phải bằng chứng trùng lặp.
Đó là độ phủ lịch sử đã được giữ lại trong kho.

## 8) Khuyến nghị enterprise (bước tiếp theo)

Ưu tiên cao:
- hệ thống registry báo cáo (`--report`)
- version hóa và validate JSON schema cho summary
- báo cáo attribution cho portfolio (đóng góp theo strategy, symbol, drawdown)

Ưu tiên trung bình:
- engine retention policy để tối ưu lưu trữ (archive/prune theo config)
- mở rộng audit chất lượng (gap checks và kiểm tra OHLC)
- cơ chế override rủi ro theo từng leg trong portfolio
