---
trigger: model_decision
description: "Luật mô phỏng khớp lệnh thực tế, chi phí giao dịch, thanh khoản và chi phí nắm giữ trong backtest định lượng (realistic execution, transaction costs, slippage, market impact, bid-ask spread, funding rate, borrow fee, rollover, gap fill)."
---

# Rule: Thực Tế Hóa Khớp Lệnh & Chi Phí Giao Dịch (Execution & Cost Realism)

## 1. Phạm vi áp dụng
Áp dụng **bắt buộc** cho mọi *Execution Simulator*, mô hình chi phí giao dịch, đánh giá lợi nhuận chiến lược, và so sánh hiệu suất giữa các chiến lược/tần suất giao dịch.

## 2. Quy tắc bắt buộc (MUST / NEVER)

### 2.1 Chi phí Giao dịch Toàn phần (All-In Transaction Costs)
- **NEVER** đánh giá hay kết luận tính khả thi của chiến lược chỉ dựa trên kết quả **Gross** (chưa trừ chi phí).
- **MUST** hạch toán tối thiểu 3 cấu phần trong mọi backtest: phí sàn/môi giới (*commission/exchange fee*, phân biệt *maker* vs *taker*), *bid-ask spread* và *slippage* (luôn bất lợi theo hướng lệnh: mua cao hơn, bán thấp hơn).
- **MUST** chạy kiểm tra độ nhạy chi phí ở mức `1x` (cơ sở) và `2x` (stress); nếu chiến lược mất kỳ vọng dương hoặc Sharpe sụp đổ khi nhân đôi chi phí, **MUST** gắn cờ *cost-fragile*.

### 2.2 Cơ chế Khớp lệnh Thực tế (Order Fill Realism)
- **Limit Order**: **NEVER** giả định khớp trọn ngay khi giá chạm đúng mức limit (`low <= limit` với lệnh mua) mà không xét điều kiện giá xuyên qua (*trade-through*) hoặc xác suất xếp hàng (*queue position*).
- **Stop / Stop-Loss & Gap**: Khi bar thực thi mở cửa nhảy gáp vượt qua mức kích hoạt stop, **MUST** khớp tại giá mở cửa thực tế của bar cộng slippage; **NEVER** khớp tại mức giá stop lý tưởng nằm trong khoảng trống giá.
- **Biên độ & Thứ tự nội bar (Intrabar Realism)**: **NEVER** tạo giá khớp nằm ngoài `[low, high]` của bar thực thi (trừ khi mô phỏng trượt giá vượt biên có tài liệu rõ). Khi cả Stop-Loss và Take-Profit cùng nằm trong biên độ 1 bar và không có dữ liệu tick/sub-bar, **MUST** áp dụng quy tắc bảo thủ (*worst-case*: SL kích hoạt trước TP).

### 2.3 Thanh khoản & Tác động Thị trường (Liquidity & Market Impact)
- **MUST** giới hạn khối lượng khớp theo tỷ lệ thanh khoản thực tế (*participation rate* theo `% bar volume` hoặc `% ADV`); **NEVER** giả định thanh khoản vô hạn cho tài sản vốn hóa nhỏ hoặc khung thời gian thấp.
- **MUST** áp dụng mô hình tác động thị trường phi tuyến (như *square-root impact* phụ thuộc biến động và tỷ lệ khối lượng) khi quy mô lệnh đáng kể so với sổ lệnh hoặc chiến lược có *turnover* cao.

### 2.4 Chi phí Nắm giữ theo Lớp tài sản (Holding Costs & Carry)
- **Crypto 24/7 (Perpetual / Margin)**: **MUST** hạch toán *perpetual funding rate* định kỳ (ví dụ mỗi 8 giờ), lãi vay ký quỹ (*margin borrow*) khi bán khống, và cơ chế *maintenance margin / liquidation*.
- **Equities / ETF**: **MUST** hạch toán phí vay cổ phiếu (*stock borrow / hard-to-borrow*) cho vị thế Short, điều chỉnh dòng tiền cổ tức (*dividend*) qua ngày giao dịch không hưởng quyền, và hạn chế bán khống (*short availability*).
- **Futures / FX**: **MUST** tính chi phí *contract rollover* (spread + slippage khi chuyển kỳ hạn), phí qua đêm (*overnight swap/carry* với FX), ký quỹ (*initial/maintenance margin*) và *contract multiplier / tick size*.

## 3. Kiểm chứng nhanh
- [ ] Báo cáo backtest luôn hiển thị đồng thời **Gross vs Net**, tổng chi phí (% lợi nhuận bị ăn mòn) và *annualized turnover*.
- [ ] Unit test xác nhận: stop order bị gap khớp tại giá mở cửa + slippage; xung đột SL/TP trong cùng 1 bar xử lý theo *worst-case*.
- [ ] Chi phí nắm giữ đặc thù (funding / borrow / roll / carry) đã được bật đúng lớp tài sản.
- [ ] Chiến lược vượt qua bài kiểm tra *Cost Stress 2x* mà không sụp đổ cấu trúc lợi nhuận.
