---
name: live-drift-and-postmortem
description: "Giám sát vận hành live, phân rã độ lệch thực tế so với mô phỏng và thực hiện hậu kiểm sự cố chuẩn quỹ định lượng (live drift monitoring, execution drift, Implementation Shortfall, live vs paper vs backtest reconciliation, alpha decay vs regime shift, CUSUM drawdown tracking, escalation de-risking, strategy retirement, blameless postmortem, 5 Whys, CAPA). Kích hoạt khi theo dõi định kỳ chiến lược đang chạy Paper/Live, khi hiệu suất thực tế lệch khỏi kỳ vọng backtest, khi trượt giá/chi phí tăng bất thường, hoặc ngay sau bất kỳ sự cố kỹ thuật/rủi ro nào."
---

# Skill: Giám Sát Độ Lệch Live & Hậu Kiểm Sự Cố (Live Drift & Postmortem)

Mục tiêu: Phân biệt chính xác giữa **lỗi kỹ thuật (Parity Bug)**, **rò rỉ chi phí thực thi (Implementation Shortfall)**, **biến động chế độ thị trường (Regime Shift)** và **suy tàn alpha thực sự (Alpha Decay)** — từ đó ra quyết định can thiệp có kỷ luật và chuyển hóa mọi sự cố thành lớp phòng vệ vĩnh viễn qua *Blameless Postmortem*.

## Bước 0: Self-Discovery & Gap Check (Bắt Buộc Trước Khi Làm)
1. Tự khảo sát hạ tầng vận hành của dự án hiện hành để xác định: *Live Trade Blotter / Execution Telemetry*, *Concurrent Paper/Shadow Runner*, *Reconciliation Logs*, *Risk/Alert Events* và *Backtest Replay Capability*.
2. Lập bảng **Khoảng trống Quan sát (Observability Gap)**:
   - Hệ thống có ghi nhận đồng thời `decision_timestamp`, `arrival_price` (mid/mark tại lúc ra quyết định), `order_submit_timestamp`, `fill_price`, phí thực tế và funding/borrow thực tế không?
   - Có chạy *Concurrent Shadow/Paper* hoặc khả năng *Backtest Replay* trên chính lát cắt dữ liệu live để tách lỗi quyết định khỏi trượt giá thị trường không?
3. Nếu thiếu dữ liệu đo lường cơ bản (ví dụ không có `arrival_price`) → ghi rõ là hành động khắc phục ưu tiên cao, đồng thời ước lượng cận dưới/cận trên trung thực thay vì suy đoán.

## Bước 1: Phân Rã Độ Lệch 3 Lớp (Live – Paper – Backtest Drift Decomposition)
Thực hiện đối chiếu song song trên **cùng khoảng thời gian và cùng tập tài sản**:
1. **Lớp 1 — Decision / Parity Drift (`Concurrent Paper` vs `Backtest Replay`)**:
   - So sánh tín hiệu, dự báo chuẩn hóa, vị thế mục tiêu và số lượng lệnh phát sinh.
   - Mọi sai lệch > 0 (trừ sai số làm tròn không đáng kể) đều là **Lỗi Kỹ Thuật (Bug)** (ví dụ lệch đồng hồ bar-close, dữ liệu live khác dữ liệu lịch sử sau điều chỉnh, lỗi warm-up hoặc trạng thái sau restart) → **Ưu tiên sửa ngay, không đổ tại thị trường**.
2. **Lớp 2 — Execution Drift / Implementation Shortfall (`Live Actual` vs `Concurrent Paper`)**:
   - Quy đổi toàn bộ chênh lệch thực thi sang **basis points (bps)** trên mỗi đơn vị giá trị giao dịch (*notional traded*) và % NAV, tách thành 4 cấu phần:
     - **Delay Cost**: chênh lệch giá từ lúc ra quyết định đến lúc lệnh tới sàn (độ trễ mạng/xử lý/đợi xác nhận nến).
     - **Spread & Market Impact (Realized Slippage)**: chênh lệch giữa giá khớp thực tế và giá *arrival mid* tại thời điểm gửi lệnh.
     - **Missed-Fill / Opportunity Cost**: tổn thất từ lệnh limit không khớp, bị hủy một phần hoặc bị từ chối bởi sàn/risk gate.
     - **Explicit Fees & Carry**: phí taker/maker thực tế, Crypto funding rate, Equities short borrow fee, Futures roll cost, FX swap.
   - So sánh *Realized Implementation Shortfall* với giả định chi phí trong Backtest: nếu thực tế vượt $> 1.5\times$ giả định một cách có hệ thống → phải hiệu chỉnh ngay mô hình chi phí trong Backtest và tối ưu thuật toán thực thi.
3. **Lớp 3 — Model / Market Drift (`Backtest Replay giai đoạn Live` vs `Phân phối OOS lịch sử`)**:
   - Đánh giá xem bản thân logic chiến lược (khi không có bug và ở chi phí chuẩn) đang hoạt động trong vùng bình thường hay bất thường so với kỳ vọng ngoài mẫu.

## Bước 2: Chẩn Đoán Suy Giảm — Nhiễu Ngẫu Nhiên vs Regime Shift vs Alpha Decay
Không bao giờ tắt chiến lược theo cảm xúc sau vài lệnh thua, cũng không bao giờ "gồng hy vọng" khi edge đã chết:
1. **Kiểm tra Xác suất Thống kê (Normal Variance vs Structural Break)**:
   - Tính phân vị của Live Return / Live Sharpe / Live Drawdown trong phân phối *Block Bootstrap* từ chuỗi OOS lịch sử (cùng độ dài thời gian).
   - Dùng biểu đồ kiểm soát tích lũy (**CUSUM** hoặc **Page-Hinkley**) trên chuỗi lợi nhuận chuẩn hóa theo biến động để phát hiện điểm gãy cấu trúc sớm.
2. **Kiểm tra Tính Nhất Quán Theo Chế Độ (Regime Consistency)**:
   - Đối chiếu chế độ thị trường hiện tại (biến động, xu hướng/chop, tương quan, thanh khoản): nếu hiệu suất live khớp với kỳ vọng có điều kiện trong cùng regime quá khứ → đây là **Regime Shift** (tôn trọng Risk Engine hiện có, không chỉnh tham số kiểu curve-fitting).
3. **Nhận diện Dấu hiệu Alpha Decay / Crowding**:
   - *Realized IC* giảm bền bỉ ngay cả trong regime vốn thuận lợi;
   - *Implementation Shortfall* phình to quanh đúng thời điểm chiến lược tái cân bằng (dấu hiệu crowding hoặc vượt năng lực thanh khoản);
   - Thay đổi cấu trúc vĩnh viễn của thị trường (biểu phí sàn, cơ chế funding/margin, quy định bán khống, biên độ giá, cấu trúc thanh khoản).

## Bước 3: Thang Phản Ứng, Hạ Quy Mô & Khai Tử Chiến Lược (Escalation & Retirement)
Áp dụng ma trận phản ứng định trước (tránh xử lý tùy tiện trong lúc căng thẳng):
- **Mức 1 — Watch (Theo dõi tăng cường)**: Execution Drift vượt $1.25\times\text{–}1.5\times$ giả định hoặc DD chạm vùng cảnh báo sớm → tăng tần suất đối soát, **đóng băng kế hoạch nâng vốn**.
- **Mức 2 — De-Risk / Throttle (Hạ quy mô)**: Implementation Shortfall kéo dài $> 1.5\times\text{–}2\times$ giả định, hoặc Live DD vượt ngưỡng mềm (ví dụ vượt phân vị 90%–95% phân phối OOS) → hạ tỷ trọng vốn (ví dụ còn 50%) hoặc chuyển chế độ *reduce-only* trong khi điều tra.
- **Mức 3 — Halt / Kill-Switch (Dừng khẩn cấp)**: Xuất hiện *Parity Bug* nghiêm trọng, sai lệch đối soát vị thế (*position mismatch*) chưa giải thích được, sự cố API/hạ tầng mất kiểm soát, hoặc chạm *Hard DD / Daily Loss Limit* → kích hoạt **Fail-Closed Halt**, đưa danh mục về trạng thái an toàn và mở Postmortem bắt buộc.
- **Khai tử có kỷ luật (Strategy Retirement)**: Ngừng vĩnh viễn chiến lược khi giả thuyết kinh tế gốc không còn tồn tại hoặc hiệu suất đã điều chỉnh theo regime nằm dưới ngưỡng chấp nhận qua đủ chu kỳ độc lập sau khi đã kiểm tra không phải lỗi thực thi.

## Bước 4: Hậu Kiểm Không Đổ Lỗi (Blameless Postmortem) & Vòng Lặp Phản Hồi
1. Mọi sự cố Mức 2/3, sai lệch đối soát, lệnh đặt sai hoặc tổn thất vượt mô hình rủi ro đều **MUST** được ghi nhận theo mẫu chuẩn tại [postmortem_template.md](./resources/postmortem_template.md).
2. **Nguyên tắc Blameless & Hệ thống**: Tập trung vào lỗi quy trình, khoảng trống kiểm soát, giả định sai và thiếu sót kỹ thuật — không đổ lỗi cá nhân. Truy nguyên bằng **5 Whys** và lượng hóa đầy đủ tác động tài chính (USD, bps, % NAV).
3. **Khép kín vòng phản hồi (Closing the Loop)**:
   - Mọi lỗi kỹ thuật phải đi kèm **Regression Test** tự động để không tái diễn.
   - Mọi phát hiện về trượt giá/phí/funding/rollover thực tế phải được cập nhật ngược lại vào **Execution Simulator & Cost Model** của hệ thống nghiên cứu.
   - Chiến lược bị Halt chỉ được bật lại sau khi hoàn tất toàn bộ hành động khắc phục bắt buộc và vượt qua **Re-Entry Gate** (kiểm tra lại parity + chạy lại Canary nếu thay đổi logic).

## Bước 5: Đầu Ra Chuẩn
Trả về một trong hai sản phẩm (hoặc cả hai khi có sự cố):
1. **Live Drift Scorecard (Định kỳ)**: Bảng đối chiếu Live vs Paper vs Backtest Replay, phân rã Implementation Shortfall (bps), đánh giá Regime vs Alpha Decay và mức hành động (`NORMAL` / `WATCH` / `DE-RISK` / `HALT`).
2. **Blameless Postmortem Report (Khi có sự cố)**: Điền đầy đủ theo [postmortem_template.md](./resources/postmortem_template.md) kèm danh sách CAPA có người chịu trách nhiệm, thời hạn và điều kiện mở lại hệ thống.
