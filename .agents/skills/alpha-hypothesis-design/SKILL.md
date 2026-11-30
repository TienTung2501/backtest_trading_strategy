---
name: alpha-hypothesis-design
description: "Thiết kế giả thuyết alpha và bản đặc tả nghiên cứu định lượng trước khi backtest (pre-registered research spec, alpha hypothesis design, economic rationale, failure modes, trial budget N_trials, holdout split, pass/fail criteria). Kích hoạt bất cứ khi nào bắt đầu nghiên cứu chiến lược mới, thêm tín hiệu/factor mới, hoặc điều chỉnh lớn giả thuyết giao dịch trước khi chạy tối ưu tham số."
---

# Skill: Thiết Kế Giả Thuyết Alpha & Đặc Tả Nghiên Cứu (Alpha Hypothesis Design)

Biến một ý tưởng giao dịch thành **Bản Đặc Tả Nghiên Cứu Đăng Ký Trước (Pre-Registered Research Specification)** có cơ sở kinh tế, tiêu chí kiểm chứng định lượng và ranh giới chống data snooping **trước khi chạy backtest đầu tiên**.

---

## Bước 0: Self-Discovery & Gap Check (Bắt Buộc Trước Khi Thiết Kế)

Trước khi chốt bản đặc tả, **MUST** khảo sát codebase hiện hành để ánh xạ các thành phần tương ứng và ghi nhận khoảng trống (Gap) so với chuẩn quỹ:

1. **Market Data Store**: Xác định dữ liệu sẵn có (OHLCV, funding rate, corporate actions, constituents lịch sử, múi giờ UTC, độ sâu lịch sử) → Ghi rõ thiếu sót (ví dụ: chưa có lịch sử delisted, chưa có funding/borrow series).
2. **Signal / Forecast Layer**: Xác định cách hệ thống tách tín hiệu định hướng khỏi lớp định cỡ vị thế và phân bổ danh mục.
3. **Execution & Cost Simulator**: Xác định các loại chi phí và cơ chế khớp lệnh đã được mô phỏng (commission, spread, slippage, gap-fill, funding/borrow/roll).
4. **Validation & Experiment Tracker**: Kiểm tra hệ thống đã có cơ chế khóa Holdout, đếm tổng số thử nghiệm `N_trials` và lưu log thử nghiệm thất bại hay chưa.

> **Nguyên tắc**: Không hạ chuẩn giả thuyết để chiều theo thiếu sót của engine hiện tại. Mọi thiếu sót của codebase phải được ghi rõ vào mục *Known Infrastructure Gaps* để xử lý hoặc trừ biên an toàn khi đánh giá.

---

## Quy Trình Thực Thi (5 Bước Chuẩn Quỹ)

### Bước 1: Định Nghĩa Cơ Chế Kinh Tế & Cấu Trúc Lỗ (Economic Rationale & Failure Modes)
- **Nguồn gốc lợi nhuận (Edge Source)**: Nêu rõ *vì sao alpha tồn tại* và *ai là bên chịu lỗ* — chọn và lý giải rõ thuộc nhóm nào: *Risk Premia* (carry, trend, volatility), *Behavioral Bias* (under-reaction, herding, disposition effect), *Structural / Forced Flow* (rebalancing, liquidation cascades, hedging pressure), hay *Liquidity Provision*.
- **Cấm mô tả thuần chỉ báo**: Một câu như *"MA nhanh cắt MA chậm thì mua"* **không phải** giả thuyết; phải chỉ rõ giả thuyết về hành vi giá/dòng tiền đằng sau hiện tượng đó.
- **Chế độ thất bại kỳ vọng (Adverse Regimes)**: Liệt kê trước các bối cảnh thị trường mà chiến lược **dự kiến sẽ thua lỗ** (ví dụ: sideways whipsaw, volatility compression, liquidity freeze, regime shift) để về sau phân biệt giữa *drawdown bình thường theo thiết kế* và *alpha bị hỏng*.

### Bước 2: Khóa Phạm Vi Vũ Trụ, Lớp Tài Sản & Hợp Đồng Dữ Liệu
Xác định rõ tài sản mục tiêu, khung thời gian tín hiệu, thời gian nắm giữ kỳ vọng (*holding horizon*) và yêu cầu dữ liệu theo từng lớp tài sản:

| Lớp tài sản | Chuẩn năm & lịch | Chi phí & dữ liệu bắt buộc ghi rõ trong Spec |
| :--- | :--- | :--- |
| **Crypto 24/7** | 365 ngày/năm, không đóng cửa cuối tuần | Spot vs Perpetual Futures; maker/taker fee; lịch sử funding rate (8h/chu kỳ); bộ lọc thanh khoản 24h volume; rủi ro delisting/stablecoin depeg. |
| **Equities / ETF** | ~252 phiên/năm, có overnight gap | Total-return adjusted cho tính chỉ báo vs raw/unadjusted cho khối lượng & giá khớp; point-in-time constituents (chống survivorship bias); short borrow fee & locate; corporate actions. |
| **Futures / FX** | ~252–260 ngày/năm, giao dịch theo phiên | Back-adjusted continuous series cho tín hiệu vs giá hợp đồng thực & chi phí roll cho PnL; multiplier/margin; FX swap/carry (rollover 17:00 NY). |

### Bước 3: Tách Bạch Bốn Lớp Kiến Trúc Của Chiến Lược
Để đánh giá chính xác *raw alpha* trước khi tối ưu hóa danh mục, Spec **MUST** định nghĩa tách biệt 4 lớp chuẩn:
1. **Signal / Forecast Layer**: Quy tắc toán học sinh tín hiệu thuần nhân quả tại thời điểm đóng nến `t`, không nhìn trước dữ liệu tương lai, phạm vi tham số gọn (ưu tiên ≤ 3–5 tham số bậc tự do có ý nghĩa kinh tế).
2. **Position Sizing & Risk Layer**: Chuẩn hóa biến động mục tiêu (*volatility targeting* hoặc *risk-per-trade*) ở mức cơ sở để mọi so sánh giữa các giả thuyết công bằng; không dùng đòn bẩy hoặc trailing stop tối ưu quá mức để che giấu tín hiệu yếu.
3. **Portfolio Allocation Layer**: Cách phân bổ ngân sách rủi ro, xử lý tương quan đa tài sản/đa chiến lược và giới hạn phơi nhiễm hợp nhất (mặc định *single-asset / equal-risk baseline* khi kiểm định raw alpha).
4. **Execution Layer**: Thời điểm khớp lệnh hợp lệ (`open[t+1]` hoặc thực thi có độ trễ), mô hình chi phí/trượt giá, giới hạn tỷ lệ tham gia thanh khoản (*participation rate cap*), và ngưỡng turnover mục tiêu.

### Bước 4: Khóa Phân Chia Dữ Liệu & Ngân Sách Thử Nghiệm (`N_trials`)
- **Phân chia 3 vùng bất biến**:
  - **In-Sample (IS)**: Xây dựng và kiểm chứng cơ chế.
  - **Out-of-Sample / Validation (OOS)**: Đánh giá WFA / CPCV và độ nhạy tham số.
  - **True Holdout**: Niêm phong ngay từ đầu (tối thiểu 15%–25% cuối chuỗi thời gian và bao phủ ít nhất 1 biến động chế độ rõ rệt); chỉ mở **1 lần duy nhất** ở cổng nghiệm thu cuối.
- **Ngân sách thử nghiệm (`N_trials` Budget)**: Khóa trước số lượng cấu hình tối đa được phép thử (ví dụ: `N_trials ≤ 20` cho vòng đầu). Mọi biến thể đã chạy đều phải cộng dồn vào `N_trials` để tính Deflated Sharpe Ratio (DSR) ở giai đoạn kiểm định.
- **Giả định chi phí cơ sở**: Khóa sẵn cấu hình *Baseline All-In Cost* (`1x`) và kịch bản khắc nghiệt (`2x`) theo đúng lớp tài sản trước khi nhìn thấy đường cong equity.

### Bước 5: Đặt Trước Tiêu Chí Pass/Fail & Điều Kiện Bác Bỏ (Kill Criteria)
Chốt sẵn ngưỡng định lượng tối thiểu cho OOS **trước khi chạy thực nghiệm**, bao gồm:
- Hiệu suất ròng sau chi phí `1x` và khả năng sống sót ở chi phí `2x` (Net Sharpe, CAGR/MAR, Profit Factor).
- Độ dài lịch sử, số giao dịch hoặc số quan sát độc lập tối thiểu phù hợp tần suất giao dịch.
- Độ ổn định quanh tham số mục tiêu (*parameter plateau* ±10%–20%) và không phụ thuộc vào vài lệnh ngoại lai (*top-5% outlier removal*).
- **Kill Criteria (Điều kiện dừng ngay)**: Ghi rõ điều kiện buộc loại bỏ hoặc lưu trữ giả thuyết mà không được phép "chỉnh thêm bộ lọc để cứu kết quả" (post-hoc rationalization).

---

## Tài Liệu & Biểu Mẫu Kèm Theo

- Sử dụng đầy đủ biểu mẫu chuẩn tại [research_spec_template.md](./resources/research_spec_template.md) để lập hồ sơ giả thuyết trước khi viết code hoặc chạy backtest.

---

## Đầu Ra Bắt Buộc & Cổng Nghiệm Thu (Spec Gate)

Mọi phiên áp dụng Skill này **MUST** tạo ra một bản **Pre-Registered Research Spec** hoàn chỉnh theo template kèm bảng **Self-Discovery Gap Check**, và tự chấm theo 5 câu hỏi cổng:
1. Cơ chế kinh tế & đối tác chịu lỗ đã rõ ràng (không thuần tối ưu chỉ báo)?
2. Yêu cầu dữ liệu, chuẩn hóa năm và chi phí đã phản ánh đúng lớp tài sản mục tiêu?
3. Ranh giới `IS / OOS / True Holdout` và ngân sách `N_trials` đã được khóa trước khi chạy backtest?
4. Tiêu chí `Pass / Fail` và `Kill Criteria` đã định lượng tường minh?
5. Mọi khoảng trống hạ tầng (Infrastructure Gaps) của codebase hiện tại đã được ghi nhận công khai?

- Chỉ chuyển sang giai đoạn lập trình/chạy backtest khi **5/5 câu hỏi đạt `PASS`** (`SPEC_APPROVED`). Nếu thiếu bất kỳ mục nào → giữ trạng thái `SPEC_DRAFT` và bổ sung trước.
