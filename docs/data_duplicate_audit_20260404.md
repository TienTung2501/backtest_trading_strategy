# Báo Cáo Kiểm Toán Trùng Lặp Dữ Liệu (2026-04-04)

## Phạm vi

- Quét toàn bộ dữ liệu trong `storage/candles`
- Bao phủ tất cả symbol và timeframe
- Hạng mục kiểm tra:
  - bản ghi trùng lặp bên trong từng file parquet
  - bản ghi trùng lặp giữa các file parquet theo năm trong cùng nhóm symbol/timeframe

## Tóm tắt kết quả

- số nhóm đã kiểm toán: 14
- số nhóm có trùng lặp: 0
- hành động dọn dẹp cần thiết: không có

## Ảnh chụp nhanh theo nhóm

- ADAUSD 1m: 4,157,108 dòng, trùng lặp 0
- BNBUSD 1m: 4,388,079 dòng, trùng lặp 0
- BTCUSD 1d: 4,198 dòng, trùng lặp 0
- BTCUSD 1m: 4,504,293 dòng, trùng lặp 0
- CL_F 1d: 6,417 dòng, trùng lặp 0
- DOGEUSD 1m: 3,520,083 dòng, trùng lặp 0
- ETHUSD 1m: 4,504,293 dòng, trùng lặp 0
- EURUSD_X 1d: 5,782 dòng, trùng lặp 0
- GC_F 1d: 6,408 dòng, trùng lặp 0
- GLD 1d: 5,363 dòng, trùng lặp 0
- QQQ 1d: 6,796 dòng, trùng lặp 0
- SPY 1d: 8,338 dòng, trùng lặp 0
- TNX 1d: 9,086 dòng, trùng lặp 0
- USO 1d: 5,014 dòng, trùng lặp 0

## Diễn giải

Dải lịch sử dài (ví dụ BTCUSD 1d từ 2014 đến 2026) phản ánh độ phủ dữ liệu, không phải dấu hiệu trùng lặp.

## Bộ lệnh vận hành liên quan

- kiểm toán: `python main.py --data-audit`
- dọn trùng lặp (khi phát hiện): `python main.py --data-clean-duplicates`
