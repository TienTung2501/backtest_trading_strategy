# Chuẩn Dữ Liệu Và Báo Cáo (Mặt Bằng Enterprise)

## 1) Mô hình lưu trữ dữ liệu hiện tại

- Engine lưu trữ: Parquet phân vùng theo năm tại `storage/candles/<SYMBOL>/<TIMEFRAME>/<YEAR>.parquet`
- Metadata:
  - toàn cục: `storage/candles/metadata.json`
  - theo symbol: `storage/candles/<SYMBOL>/metadata.json`
- Hành vi chống trùng lặp khi lưu:
  - hợp nhất dữ liệu cũ và mới theo timestamp
  - giữ bản ghi mới nhất nếu trùng timestamp

## 2) Hành vi tải dữ liệu hiện tại

- `SyncMarketDataUseCase` đã hỗ trợ cửa sổ incremental:
  - Nếu khoảng thời gian yêu cầu đã phủ đủ cục bộ và `overwrite=false` thì bỏ qua fetch.
  - Nếu chỉ thiếu phần đầu/đuôi thì chỉ fetch phần bị thiếu.
  - Nếu `overwrite=true` thì fetch toàn bộ cửa sổ yêu cầu và ghi đè các phân vùng năm bị ảnh hưởng.

## 3) Chính sách dữ liệu crypto trong hệ thống

- Dữ liệu chuẩn đầu vào cho crypto là 1m (khi khả dụng).
- Khi timeframe yêu cầu thiếu/khuyết, data feed có thể resample từ 1m rồi hợp nhất.
- Cách làm này cho phép:
  - chạy backtest 1d/1h/timeframe khác ngay cả khi chỉ lưu 1m
  - mở rộng độ phủ timeframe cao hơn từ dữ liệu 1m mới mà không cần backfill thủ công

## 4) Vì sao BTCUSD 1d có thể xuất hiện dải 2014-2026

- Lịch sử BTC theo ngày thường bắt đầu quanh năm 2014 ở các nguồn công khai.
- Nếu trước đó đã fetch theo cửa sổ rộng, các phân vùng theo năm sẽ giữ toàn bộ dải này.
- Đây không phải lỗi nghiệp vụ, nhưng có thể chưa tối ưu dung lượng cục bộ nếu chỉ dùng cửa sổ ngắn.

## 5) Chuẩn enterprise khuyến nghị

- Áp dụng mô hình 3 tầng:
  - Bronze: dữ liệu bar thô bất biến từ nhà cung cấp (crypto ưu tiên 1m)
  - Silver: dữ liệu chuẩn hóa đã làm sạch và chống trùng lặp (vẫn lấy 1m làm gốc)
  - Gold: dữ liệu tổng hợp vật lý cho các timeframe/range dùng thường xuyên
- Chính sách lưu giữ:
  - khai báo retention theo từng nhóm tài sản/timeframe trong config
  - lên lịch prune hoặc archive cho các năm dữ liệu nguội
- Chính sách fetch:
  - mặc định incremental (đã triển khai)
  - tùy chọn job đối soát toàn phần định kỳ (khung giờ thấp tải)
- Kiểm soát chất lượng dữ liệu:
  - kiểm tra duplicate index
  - kiểm tra gap theo lịch timeframe
  - kiểm tra bất thường OHLC (`low <= open/close <= high`)

## 6) Trạng thái và định hướng kiến trúc báo cáo

Triển khai hiện tại đã có các khối báo cáo tái sử dụng:
- chi tiết theo giao dịch
- tổng hợp theo symbol
- tổng hợp định kỳ tháng/năm

Để tránh phải viết lại về sau, cần giữ hợp đồng mở rộng sau:
- schema lõi của báo cáo ổn định: `run`, `summary`, `metrics`, `reports`
- thêm khối đặc thù theo mode dưới namespace rõ ràng:
  - `reports.single.*` cho góc nhìn chiến lược đơn
  - `reports.portfolio.*` cho phân bổ/attribution/risk contribution
- không phá khóa cũ; chỉ bổ sung field tương thích ngược
- version hóa schema báo cáo (ví dụ `report_schema_version`)

## 7) Khuyến nghị vận hành

- Vận hành hằng ngày: fetch incremental, chạy strategy/portfolio, lưu summary/trades.
- Trong cửa sổ bảo trì:
  - chạy audit chất lượng dữ liệu
  - prune dữ liệu timeframe cao bị chồng lấn bởi 1m (`python main.py --data-prune-derived-from-1m`)
  - làm mới metadata
  - prune/archive ngoài chính sách retention
