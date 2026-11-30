---
name: market-data-audit
description: "Kiểm toán toàn diện chất lượng dữ liệu thị trường OHLCV và chuỗi phụ trợ trước khi nghiên cứu hoặc backtest (market data audit, UTC timestamp monotonicity, missing bars, OHLCV invariants, outlier quarantine, corporate actions split/dividend, survivorship bias, futures rollover, crypto funding rate & mark price, HTF resampling, multi-asset alignment, data lineage). Kích hoạt bất cứ khi nào nạp nguồn dữ liệu mới, thêm tài sản/khung thời gian mới, thay đổi bộ tổng hợp nến, hoặc trước khi tin tưởng một bộ dữ liệu cho backtest và giao dịch thực."
---

# Skill: Kiểm Toán Dữ Liệu Thị Trường (Market Data Audit)

Mục tiêu: Đảm bảo mọi chuỗi dữ liệu đưa vào nghiên cứu, backtest và giao dịch thực tuân thủ nghiêm ngặt tính toàn vẹn thời gian, bất biến toán học OHLCV và đặc thù tài chính của từng lớp tài sản — loại bỏ hoàn toàn nguyên nhân *"rác vào → rác ra"* (garbage in, garbage out) và rò rỉ dữ liệu ẩn từ khâu dữ liệu.

## Bước 0: Self-Discovery & Gap Check (Bắt Buộc Trước Khi Làm)
1. Tự khảo sát mã nguồn dự án hiện hành để xác định các thành phần tương ứng: *Market Data Store*, *Ingestion / Sync Pipeline*, *Resampler / Multi-Timeframe Aggregator*, *Corporate Action / Roll Adjustment Layer* và *Data Quality / Audit Tooling*.
2. Lập bảng đối chiếu **Khoảng trống (Gap)** giữa hạ tầng dữ liệu hiện tại với chuẩn ngành:
   - Có cưỡng chế UTC tăng nghiêm ngặt và chống trùng lặp timestamp hay không?
   - Có tách biệt *Raw Immutable Layer* với *Curated / Adjusted Layer* và cơ chế cách ly (*quarantine*) dữ liệu lỗi hay không?
   - Có xử lý đúng đặc thù lớp tài sản (split/dividend, delisted universe, futures back-adjusted vs unadjusted, crypto mark price & funding) hay đang dùng một chuỗi OHLCV phẳng cho mọi mục đích?
3. Ghi rõ các Gap phát hiện được vào đầu báo cáo; không mặc nhiên bỏ qua lỗ hổng chỉ vì hệ thống hiện tại chưa hỗ trợ.

## Bước 1: Kiểm Toán Thời Gian, Độ Đơn Điệu & Lịch Thị Trường
1. **Chuẩn hóa UTC & Đơn điệu nghiêm ngặt**:
   - Xác minh 100% timestamp ở múi giờ `UTC`, đơn điệu tăng nghiêm ngặt ($t_i > t_{i-1}$), `0` bản ghi trùng lặp (duplicate), `0` timestamp tương lai ($t_i > t_{\text{now}}$).
   - Xác nhận quy ước `bar_open` hoặc `bar_close` nhất quán xuyên suốt kho dữ liệu, bộ tổng hợp và động cơ thực thi; mọi quyết định giao dịch chỉ được dùng nến sau khi đã đóng hoàn toàn.
2. **Kiểm toán Khoảng trống (Gaps & Missing Bars) theo lịch chuẩn từng thị trường**:
   - **Crypto 24/7**: Kỳ vọng chuỗi liên tục 24/7/365; mọi khoảng trống phải phân loại rõ là *ngừng bảo trì/outage sàn* hay *mất dữ liệu thu thập*.
   - **Equities/ETF**: Đối chiếu lịch phiên chính thức (trading calendar, ngày lễ, phiên nửa ngày, chuyển giờ mùa hè DST); không báo giả ngày nghỉ là gap, nhưng phải phát hiện thiếu phiên hoặc dừng giao dịch (*trading halts*).
   - **Futures/FX**: Đối chiếu lịch đóng/mở cuối tuần và khoảng nghỉ bảo trì hàng ngày (*daily maintenance break*).

## Bước 2: Kiểm Toán Bất Biến OHLCV & Phát Hiện Bất Thường
1. **Bất biến cứng (Hard Invariants)**:
   - Xác minh trên 100% bản ghi: $H \ge \max(O, C) \ge \min(O, C) \ge L$, $V \ge 0$, `0` giá trị `NaN`/`Inf`.
   - Kiểm tra giá dương ($L > 0$); chỉ chấp nhận giá $\le 0$ khi có cờ ngoại lệ tường minh cho hợp đồng tương lai đặc biệt (ví dụ sự kiện dầu thô âm lịch sử).
2. **Bất thường giá & khối lượng (Anomalies & Bad Ticks)**:
   - Phát hiện *bad ticks / fat-finger spikes*: lợi nhuận đơn nến vượt ngưỡng thống kê cục bộ ($|r_t| > k \cdot \text{MAD}$ hoặc râu nến kéo dài cực đoan nhưng nến kế tiếp hồi ngay về mức cũ kèm volume bất thường).
   - Phát hiện *stale / flat-line data*: chuỗi dài $O=H=L=C$ hoặc $V=0$ lặp lại bất thường (chỉ dấu feed bị treo hoặc tài sản mất thanh khoản).
3. **Chính sách Cách ly (Quarantine — Không Bịa Dữ Liệu)**:
   - Mọi bản ghi vi phạm bất biến hoặc nghi ngờ bad tick **MUST** được gắn cờ và đưa vào danh sách *Quarantine* để kiểm tra chéo nguồn thứ hai; **NEVER** sửa đè trực tiếp trên dữ liệu thô, **NEVER** dùng `bfill` hay nội suy tuyến tính xuyên qua gap.

## Bước 3: Kiểm Toán Chuyên Biệt Theo Lớp Tài Sản
1. **Crypto 24/7 (Spot & Perpetual/Delivery Futures)**:
   - Xác minh không trộn lẫn cặp Spot với Perpetual hay nhầm tiền định giá (`USDT`, `USDC`, `USD`).
   - Đối chiếu chuỗi *Trade/Last Price* với *Mark Price* và *Index Price* (đặc biệt ở các pha biến động mạnh ảnh hưởng đến thanh lý).
   - Kiểm toán chuỗi *Funding Rate*: đúng chu kỳ sàn (8h/4h/1h), đồng bộ UTC, không bị thiếu kỳ dẫn đến đánh giá sai chi phí nắm giữ.
   - Kiểm tra lịch sử đổi mã/rebrand/delist của token để tránh đứt gãy chuỗi hoặc survivorship bias.
2. **Equities / ETF**:
   - Kiểm tra **Corporate Actions (Split & Dividend)**: phát hiện bước nhảy giá qua đêm đột ngột (ví dụ giảm đúng ~50% hoặc chia tỷ lệ nguyên) cho thấy dữ liệu chưa điều chỉnh split.
   - Xác nhận tách bạch hoặc có cơ chế quy đổi rõ ràng giữa *Adjusted Price* (dùng tính tín hiệu/lợi nhuận tổng) và *Unadjusted Price* (dùng kiểm tra khối lượng cổ phiếu nguyên, ngưỡng giá tối thiểu và dòng tiền cổ tức thực).
   - Kiểm tra **Survivorship Bias**: tập vũ trụ nghiên cứu có bao gồm mã bị hủy niêm yết/phá sản/M&A trong giai đoạn lịch sử không, hay chỉ chứa danh sách mã đang sống hiện tại?
3. **Futures & FX**:
   - Kiểm tra lịch đáo hạn và quy tắc nối chuỗi (*contract roll*: theo thanh khoản volume/open interest hay lịch cố định).
   - Xác nhận có song song chuỗi *Back-Adjusted* (cho chỉ báo/tín hiệu, tránh tạo bước nhảy giả tại ngày roll) và *Unadjusted* (cho giá khớp lệnh, ký quỹ và tính PnL thực).
   - Kiểm tra *FX Rollover / Swap* (đặc biệt triple-swap giữa tuần) và tính nhất quán nguồn giá Bid/Ask/Mid.

## Bước 4: Kiểm Toán Resampling Đa Khung (HTF) & Đồng Bộ Đa Tài Sản
1. **Xác thực HTF Resampling**: Chọn mẫu ngẫu nhiên các cửa sổ thời gian để so sánh nến khung cao tổng hợp từ khung thấp (`O=first, H=max, L=min, C=last, V=sum`) với nến khung cao gốc từ sàn; xác nhận căn lề đúng mốc UTC và không có rò rỉ nến đang chạy (*partial-bar leakage*).
2. **Đồng bộ Đa tài sản khác lịch giao dịch**: Kiểm tra khi ghép tài sản 24/7 với tài sản theo phiên (ví dụ Crypto + Equities/Futures):
   - Tuyệt đối không dùng `bfill`.
   - Chỉ được `ffill` có giới hạn thời gian (*staleness limit*) cho mục đích định giá MTM; gắn cờ `is_tradable = False` ở mọi bar ngoài phiên để cấm sinh tín hiệu và cấm khớp lệnh.

## Bước 5: Kiểm Toán Data Lineage & Xuất Data Quality Scorecard
1. Kiểm tra tính tái lập: nguồn cung cấp (*vendor/exchange*), thời điểm tải, phiên bản schema, checksum/hash dữ liệu thô, nhật ký làm sạch (*audit trail*) và khả năng dựng lại chính xác tập dữ liệu đã dùng cho một backtest cũ.
2. Trả về **Data Quality Scorecard** gồm:
   - **Phán quyết**: `PASS` | `PASS WITH QUARANTINE` | `FAIL — DO NOT BACKTEST`.
   - **Bảng chỉ số toàn vẹn**: phạm vi thời gian UTC, số nến, % missing bars (theo lịch thị trường), số duplicate, số vi phạm OHLCV, số bad-tick/stale-bar bị quarantine.
   - **Đánh giá theo lớp tài sản & Gap hạ tầng**: danh sách rủi ro tồn đọng (ví dụ thiếu delisted universe, thiếu funding series, chưa tách adjusted/unadjusted) và kế hoạch khắc phục ưu tiên.
