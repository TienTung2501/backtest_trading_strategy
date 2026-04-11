# Runbook Vận Hành Dữ Liệu

## 1. Mục tiêu

Tài liệu này mô tả đầy đủ nghiệp vụ dữ liệu mà hệ thống đang hỗ trợ:
- Fetch tài sản mới
- Cập nhật tài sản đã có (incremental)
- Backfill lịch sử còn thiếu
- Overwrite/rebuild khi cần
- Quality check và duplicate handling
- Tối ưu storage (prune dữ liệu thừa)

Mục tiêu vận hành:
- Dễ mở rộng asset nhanh
- Dễ bảo trì
- Tránh trùng lặp dữ liệu
- Tạo bộ dữ liệu ổn định cho single và portfolio backtest

## 2. Chuẩn storage hiện tại

Cấu trúc lưu trữ:
- `storage/candles/<SYMBOL>/<TIMEFRAME>/<YEAR>.parquet`
- Metadata global: `storage/candles/metadata.json`
- Metadata theo symbol: `storage/candles/<SYMBOL>/metadata.json`

Nguyên tắc:
- Index theo datetime UTC
- Merge + dedup theo timestamp khi ghi
- Metadata refresh sau mỗi lần sync/clean/prune

## 3. Policy fetch và giới hạn lịch sử

### 3.1 Timeframe
- Portfolio baseline hiện tại: `1d`
- Chỉ fetch `1d` cho bộ tài sản portfolio mở rộng
- Crypto có thể giữ `1m` làm canonical feed

### 3.2 Rule lịch sử 50 năm
- Nếu tài sản có lịch sử > 50 năm: chỉ lấy 50 năm gần nhất
- Nếu tài sản có lịch sử ngắn hơn: lấy tối đa provider có

Áp dụng đơn giản:
- `start = 1976-01-01`
- `end = ngày hiện tại`

## 4. Tất cả tính năng data hiện có

### 4.1 Data status
Lệnh:
```bash
python main.py --data-status --symbol BTCUSD
```
Tác dụng:
- Xem `first_date`, `last_date`, `bar_count` theo timeframe

### 4.2 Fetch/Yahoo sync
Lệnh:
```bash
python main.py --fetch-yf --symbol SP500_X --source-symbol ^GSPC --timeframe 1d --start 1976-01-01 --end 2026-04-06
```
Tác dụng:
- Đồng bộ dữ liệu từ Yahoo vào storage local
- Trả về `rows_fetched`, `rows_written`, `status`
- Trả về `fetched_windows` (cửa sổ thực sự đã gọi provider)

### 4.3 Incremental update cho tài sản đã có
Mục đích:
- Năm ngoái đã fetch, năm nay tiếp tục bổ sung

Lệnh khuyến nghị (được phép chạy range rộng):
```bash
python main.py --fetch-yf --symbol SP500_X --source-symbol ^GSPC --timeframe 1d --start 1976-01-01 --end 2026-04-06
```

Hệ thống sẽ tự xử lý:
- Nếu range đã đủ: `skipped=true`, `rows_fetched=0`
- Nếu thiếu đuôi (tail): chỉ fetch phần thiếu
- Nếu thiếu đầu (head): chỉ fetch phần thiếu
- Nếu thiếu cả hai đầu: fetch 2 cửa sổ head/tail

Ý nghĩa:
- Không cần tự tính toán start mới mỗi năm
- Có thể chạy lệnh cập nhật định kỳ an toàn

### 4.4 Backfill lịch sử còn thiếu
Tình huống:
- Tài sản đang bắt đầu từ 2005, cần backfill thêm 1995-2004

Lệnh:
```bash
python main.py --fetch-yf --symbol XYZ --source-symbol XYZ --timeframe 1d --start 1995-01-01 --end 2026-04-06
```

Hệ thống sẽ:
- Chỉ fetch window head chưa có
- Merge vào file năm, dedup theo timestamp

### 4.5 Overwrite/rebuild range
Tình huống:
- Provider correction
- Cần rebuild lại dữ liệu một khoảng

Lệnh:
```bash
python main.py --fetch-yf --symbol SP500_X --source-symbol ^GSPC --timeframe 1d --start 2018-01-01 --end 2026-04-06 --overwrite-data
```

Lưu ý:
- Overwrite sẽ thay thế dữ liệu năm bị ảnh hưởng
- Chỉ dùng khi có lý do nghiệp vụ rõ ràng

### 4.6 Duplicate audit
Lệnh:
```bash
python main.py --data-audit
```
Tác dụng:
- Audit duplicate trong file và cross-file theo group symbol/timeframe

### 4.7 Duplicate cleanup
Lệnh:
```bash
python main.py --data-clean-duplicates
```
Tác dụng:
- Rewrite lại partition năm nếu audit phát hiện duplicate

### 4.8 Prune dữ liệu thừa sinh từ `1m`
Lệnh:
```bash
python main.py --data-prune-derived-from-1m
```
Tác dụng:
- Với symbol có `1m`, cắt bỏ dữ liệu timeframe cao hơn bị overlap với range `1m`
- Xóa file parquet lạc chỗ ở root symbol nếu có

### 4.9 Resample fallback từ `1m` khi chạy
Tác dụng runtime:
- Nếu yêu cầu timeframe cao hơn (ví dụ `1d`) mà dữ liệu local thiếu range,
  feed có thể resample từ `1m` và merge để phục vụ backtest

Ý nghĩa:
- Sau khi prune dữ liệu `1d` overlap, hệ thống vẫn có thể chạy ổn định

## 5. Hướng dẫn nghiệp vụ cho tài sản đã có

### 5.1 Kịch bản "năm ngoái đã fetch, năm nay bổ sung"
1. Chạy cùng lệnh fetch như trước (range rộng)
2. Kiểm tra output `skipped` và `fetched_windows`
3. Kiểm tra `last_date` đã nhảy lên ngày mới nhất chưa

Checklist:
- `skipped=true` và `rows_fetched=0`: đã đủ dữ liệu
- `skipped=false` và `fetched_windows` có tail: đã bổ sung dữ liệu mới

### 5.2 Kịch bản "asset đã có nhưng bị thiếu đoạn"
1. Chạy fetch range toàn bộ mong muốn
2. Hệ thống tự phát hiện head/tail thiếu và fetch phần cần
3. Chạy `data-audit` sau khi xong

### 5.3 Kịch bản "cần rebuild toàn bộ asset"
1. Chạy fetch với `--overwrite-data` và range mong muốn
2. Chạy `data-audit`
3. Chạy `data-status` xác nhận `first/last/bar_count`

## 6. Quy trình vận hành đề xuất

### 6.1 Daily/weekly update
1. Chạy fetch incremental cho toàn bộ universe
2. Chạy `data-audit`
3. Chạy `data-status` cho các symbol trong portfolio

### 6.2 Monthly maintenance
1. `data-audit`
2. `data-clean-duplicates` (nếu cần)
3. `data-prune-derived-from-1m` (với symbol có `1m`)

### 6.3 Onboard asset mới cho portfolio
1. Chọn target symbol và source symbol
2. Fetch `1d` với `start=1976-01-01`
3. `data-audit`
4. `data-status`
5. Thêm vào config portfolio

## 7. Asset mới đã được bổ sung (`1d`)

Nhóm chỉ số Mỹ:
- SP500_X (`^GSPC`)
- NASDAQ_X (`^IXIC`)
- DOW_X (`^DJI`)
- RUSSELL_X (`^RUT`)
- NYSE_X (`^NYA`)
- VIX_X (`^VIX`)

Nhóm ETF đại diện:
- DIA
- IWM
- XLK
- XLF
- XLE
- TLT

Tất cả đã fetch theo policy 50 năm (`start=1976-01-01`).

## 8. Kiểm soát chất lượng dữ liệu

Kiểm tra bắt buộc sau mỗi đợt fetch lớn:
- `duplicate_group_count` phải = 0
- `first_date/last_date` hợp lý với loại tài sản
- `bar_count` tăng đúng kỳ vọng

Kiểm tra khuyến nghị bổ sung (roadmap):
- Gap check theo trading calendar
- OHLC sanity check: `low <= open/close <= high`
- Volume anomaly flags

## 9. Lưu ý vận hành quan trọng

- Không dùng `--overwrite-data` cho range hẹp trên symbol production nếu không cần thiết
- Ưu tiên incremental fetch mặc định
- Giữ naming convention ổn định cho target symbol
- Với portfolio, ưu tiên bộ tài sản đa dạng hóa theo asset class và regime
