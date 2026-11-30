---
trigger: model_decision
description: "Luật toàn vẹn dữ liệu thị trường, chuẩn hóa thời gian UTC, resampling đa khung (HTF), bất biến OHLCV và điều chỉnh theo lớp tài sản (data integrity, UTC timestamp, resampling, corporate actions, split/dividend adjustment, futures roll, mark price, funding rate, data lineage)."
---

# Rule: Toàn Vẹn Dữ Liệu Thị Trường & Thời Gian (Data & Time Integrity)

## Phạm vi áp dụng
Áp dụng **bắt buộc** khi tải, lưu trữ, làm sạch, resample, đồng bộ đa tài sản/đa khung thời gian (HTF) hoặc kiểm toán dữ liệu thị trường (OHLCV, tick/quote, funding, corporate actions, macro) phục vụ backtest, paper hoặc live trading.

## Quy tắc bắt buộc (MUST / NEVER)

### 1. Chuẩn hóa Thời gian & Tính Đơn điệu (UTC & Bar Semantics)
- **MUST** chuẩn hóa toàn bộ timestamp nội bộ sang **UTC** (timezone-aware), sắp xếp tăng nghiêm ngặt (`t[i] > t[i-1]`) và loại bỏ bản ghi trùng lặp có ghi log kiểm toán.
- **MUST** khóa nhất quán quy ước timestamp của thanh nến (*bar-open* hoặc *bar-close*) trên toàn hệ thống; chỉ phát hành thanh nến vào luồng tính toán khi thanh đã **đóng cửa hoàn tất**.
- **NEVER** trộn lẫn timestamp múi giờ địa phương/DST, naive datetime, hoặc ghép dữ liệu giữa các nguồn không rõ quy ước đóng nến.

### 2. Resampling Đa Khung (HTF) & Đồng bộ Đa Tài Sản
- **MUST** thực hiện resampling sang khung thời gian lớn theo đúng biên đóng nến chuẩn của sàn/UTC và chỉ công bố giá trị thanh lớn tại thời điểm đóng thanh đó.
- **MUST** áp dụng đồng bộ nhân quả (causal alignment) khi ghép tài sản khác lịch giao dịch (ví dụ Crypto 24/7 với Equities/Futures có phiên): chỉ forward-fill giá đóng cửa quan sát cuối khi chưa vượt ngưỡng cũ (staleness limit), đặt `volume = 0` trên thanh thiếu và gắn cờ trạng thái `market_open / tradable`.
- **NEVER** dùng `bfill`, nội suy tuyến tính/spline hai chiều, hay cho phép khớp lệnh trên thanh dữ liệu được điền giả khi thị trường thực tế đang đóng cửa.

### 3. Bất biến OHLCV & Xử lý Bất thường
- **MUST** kiểm tra tự động các bất biến cơ bản trước khi đưa vào nghiên cứu: `Low <= min(Open, Close) <= max(Open, Close) <= High`, `Open/High/Low/Close > 0` (trừ tài sản đặc thù được phép giá âm như hợp đồng tương lai năng lượng), `Volume >= 0`, và không chứa `NaN`/`Inf` ở cột giá.
- **MUST** phát hiện và gắn cờ (quarantine/flag) các bất thường: khoảng trống dữ liệu lớn (gap), gai giá lỗi (bad tick/spike), thanh đóng băng kéo dài (`High == Low` nhiều phiên liên tiếp); mọi bước sửa dữ liệu phải có nhật ký nguyên nhân.
- **NEVER** xóa âm thầm nến lỗi hoặc tự ý ghi đè giá trị lịch sử mà không để lại dấu vết kiểm toán.

### 4. Điều chỉnh Theo Lớp Tài Sản (Asset-Class Integrity)
- **Equities / ETF**: **MUST** tách rõ chuỗi **adjusted** (chia tách & cổ tức tái đầu tư — dùng cho tín hiệu và tính lợi nhuận tổng) với chuỗi **unadjusted** (giá thực tế — dùng cho quy tắc lot/tick, giới hạn giá tối thiểu và thanh khoản); lưu vết mã hủy niêm yết/đổi mã theo Point-in-Time.
- **Futures**: **MUST** tách bạch chuỗi liên tục đã hiệu chỉnh (**back-adjusted continuous** cho tính chỉ báo) với giá hợp đồng thực và lịch **roll** (cho tính P&L, chi phí roll và ký quỹ); **NEVER** tính tỷ suất sinh lời phần trăm trên giá back-adjusted bị âm hoặc tiến sát 0.
- **Crypto 24/7**: **MUST** thống nhất mốc đóng ngày `00:00 UTC`, phân tách rõ nguồn **spot** với **perpetual/futures**, lưu kèm **mark price** (cho định giá MTM/thanh lý) và lịch sử **funding rate** đúng kỳ thanh toán.

### 5. Bất biến Dữ liệu Thô & Truy vết (Data Lineage)
- **MUST** bảo toàn tầng dữ liệu thô bất biến (immutable raw layer) và lưu metadata tối thiểu: nguồn dữ liệu, thời điểm đồng bộ UTC, quy ước điều chỉnh và phiên bản schema.
- **NEVER** sửa tay dữ liệu lịch sử đang làm chuẩn kiểm định khiến kết quả backtest cũ không thể tái lập (non-reproducible).

## Kiểm chứng nhanh
- [ ] Mọi timestamp đều timezone-aware UTC, tăng nghiêm ngặt, 0 trùng lặp và rõ quy ước bar-open/bar-close?
- [ ] HTF resampling và đồng bộ đa lịch chỉ dùng causal alignment, 0 `bfill`/nội suy, không khớp lệnh lúc thị trường đóng?
- [ ] Đã kiểm tra đủ bất biến OHLCV (`L <= O,C <= H`, `V >= 0`), gap, bad tick và gắn cờ rõ ràng?
- [ ] Đã áp dụng đúng chuẩn điều chỉnh cho lớp tài sản (split/dividend, futures roll, spot/perp + funding/mark)?
