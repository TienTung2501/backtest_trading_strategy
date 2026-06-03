# Hướng dẫn phân tích tương quan tài sản (Correlation Analysis)

## 1) Mục tiêu
Tài liệu này hướng dẫn cách chạy phân tích tương quan giữa nhiều tài sản ($N$ tài sản) trong QuantSystem. Kết quả chính là ma trận tương quan $N \times N$, kèm bảng pairwise và rolling correlation khi cần.

## 2) Kiến trúc và nguồn dữ liệu
- Dữ liệu được đọc qua MarketDataPort và adapter Parquet nội bộ.
- Dữ liệu nến được lưu tại storage/candles theo chuẩn: storage/candles/<SYMBOL>/<TIMEFRAME>/<YEAR>.parquet.
- Nếu timeframe yêu cầu thiếu dữ liệu, hệ thống có thể resample từ 1m (nếu có) để bù.

## 3) Điều kiện dữ liệu
- Mỗi symbol phải có dữ liệu trong khoảng thời gian bạn chọn.
- Với log returns, giá phải luôn > 0.
- Số bar giao nhau giữa tất cả symbols phải >= corr-min-overlap.
- Dữ liệu được căn chỉnh theo phần giao nhau (inner join), nên nếu list quá dài và dữ liệu lệch nhau nhiều, overlap có thể không đủ.

## 4) Chạy nhanh ma trận tương quan $N \times N$
Chỉ cần truyền danh sách symbols. Không cần base.

```bash
python main.py --config run.yaml --correlation --corr-symbols BTCUSD,SP500_X,NASDAQ_X,TLT --timeframe 1d
```

Kết quả sẽ trả về ma trận tương quan cho tất cả cặp trong danh sách.

## 5) Rolling correlation (tùy chọn)
Rolling correlation chỉ tính giữa base và từng symbol còn lại. Nếu không cần rolling, không truyền corr-rolling-window.

```bash
python main.py --config run.yaml --correlation --corr-symbols BTCUSD,SP500_X,NASDAQ_X,TLT --timeframe 1d --corr-base BTCUSD --corr-rolling-window 60
```

## 6) Chạy toàn bộ tài sản 1d từ metadata
```powershell
$tf = "1d"
$meta = Get-Content "storage/candles/metadata.json" -Raw | ConvertFrom-Json
$symbols = @()
foreach ($prop in $meta.timeframes.PSObject.Properties) {
    if (@($prop.Value) -contains $tf) { $symbols += $prop.Name }
}
$symbols = $symbols | Sort-Object -Unique
$symbolArg = $symbols -join ","
python main.py --config run.yaml --correlation --corr-symbols $symbolArg --timeframe $tf
```

## 7) Tham số CLI quan trọng
- --correlation: bật chế độ phân tích tương quan.
- --corr-symbols: danh sách symbol, phân cách bằng dấu phẩy hoặc khoảng trắng.
- --corr-base: base symbol cho bảng pairwise và rolling.
- --corr-return: log hoặc simple (mặc định log).
- --corr-method: pearson hoặc spearman (mặc định pearson).
- --corr-price-field: close/open/high/low (mặc định close).
- --corr-rolling-window: số bar cho rolling correlation.
- --corr-min-overlap: số bar giao nhau tối thiểu (mặc định 60).
- --timeframe, --start, --end: override khung thời gian nếu cần.

## 8) Đầu ra và vị trí file
Kết quả được lưu trong thư mục results theo run. Các file chính:
- *_correlation_summary.json: tổng hợp metadata và tham số.
- *_correlation_matrix.csv: ma trận tương quan $N \times N$.
- *_correlation_pairwise.csv: tương quan base so với từng symbol.
- *_rolling_correlation.csv: rolling correlation (nếu có).

## 9) Gợi ý kiểm soát chất lượng
- Chạy data-status để xác định first_date/last_date trước khi phân tích.
- Nếu thiếu dữ liệu, chạy fetch-yf để bổ sung.
- Nếu overlap quá ít, giảm corr-min-overlap hoặc chọn ít symbols hơn.

## 10) Giải thích kết quả
- Tương quan gần 1: đi cùng chiều mạnh.
- Gần 0: tương quan thấp.
- Gần -1: đi ngược chiều mạnh.

## 11) Lỗi thường gặp
- Thiếu dữ liệu: kiểm tra storage/candles và chạy fetch nếu cần.
- Overlap quá ít: giảm --corr-min-overlap hoặc giảm số symbol.
- Log returns lỗi: kiểm tra chuỗi giá có giá <= 0.