---
name: market-regime-analysis
description: "Phân tích, phân loại chế độ thị trường không look-ahead và đánh giá hiệu suất chiến lược theo từng regime (market regime analysis, volatility regime, trend vs mean-reversion chop, correlation regime, causal online regime labeling, HMM filtered probability, hysteresis, regime attribution, conditional edge, soft regime scaling). Kích hoạt khi cần hiểu chiến lược kiếm tiền và thua lỗ trong điều kiện thị trường nào, kiểm tra giả thuyết alpha theo regime, hoặc cân nhắc thiết kế bộ lọc/điều chỉnh tỷ trọng theo chế độ thị trường."
---

# Skill: Phân Tích Chế Độ Thị Trường (Market Regime Analysis)

Mục tiêu: Phân rã hành vi thị trường thành các chế độ có ý nghĩa kinh tế rõ ràng, chẩn đoán hiệu suất có điều kiện (*conditional edge*) của chiến lược và thiết kế cơ chế thích nghi theo regime **hoàn toàn nhân quả (zero look-ahead)** mà không rơi vào bẫy overfitting ngưỡng lọc.

## Bước 0: Self-Discovery & Gap Check (Bắt Buộc Trước Khi Làm)
1. Tự khảo sát mã nguồn dự án hiện hành để xác định: *Regime Classifier / Market State Module*, *Volatility & Trend Feature Layer*, *Performance Attribution / Tearsheet* và *Signal/Risk Integration*.
2. Đối chiếu **Khoảng trống (Gap)** so với chuẩn ngành:
   - Việc phân loại regime hiện tại (nếu có) có đang dùng toàn mẫu (*full-sample quantile*, *K-Means/HMM fit toàn chuỗi*, *centered filter*) gây look-ahead bias hay đã thuần nhân quả?
   - Hệ thống đã phân rã hiệu suất theo từng regime chưa, hay chỉ nhìn các chỉ số tổng hợp toàn giai đoạn?
   - Bộ lọc regime (nếu có) đang tắt/bật nhị phân cứng (*hard on/off switch*) hay chuyển đổi mềm (*soft scaling*)?

## Bước 1: Xác Định Các Trục Chế Độ Cốt Lõi (Core Regime Dimensions)
Chọn tối đa **2–3 trục trực giao có nền tảng kinh tế rõ ràng** (tránh chia quá vụn làm cạn cỡ mẫu trong từng ô):
1. **Trục Biến động (Volatility Regime)**:
   - *Realized Volatility* nhân quả (EWMA, Yang-Zhang hoặc ATR%) so với phân vị trượt/mở rộng (*rolling/expanding percentile*) trong quá khứ: `Low Vol`, `Normal Vol`, `High Vol`, `Crisis / Shock`.
   - *Implied Volatility & Term Structure* (khi có dữ liệu quyền chọn như VIX/DVOL): phân biệt *Contango* (bình ổn) và *Backwardation* (hoảng loạn).
2. **Trục Cấu trúc Giá (Trend vs Chop / Mean-Reversion)**:
   - Đo bằng *Kaufman Efficiency Ratio (ER)*, *ADX nhân quả*, độ phân kỳ đa khung trung bình động hoặc *Variance Ratio* trượt: phân biệt `Strong Uptrend`, `Strong Downtrend` và `Range / Whipsaw`.
3. **Trục Tương quan, Thanh khoản & Vĩ mô (Cross-Asset & Microstructure Regime)**:
   - Tương quan chéo trung bình và độ rộng thị trường (*breadth*): `High Dispersion` (tài sản phân hóa) vs `Risk-Off Correlation Spike` (tất cả cùng giảm).
   - **Theo lớp tài sản**:
     - *Crypto 24/7*: Chế độ Funding Rate dương quá nóng / âm sâu, Basis Contango vs Backwardation, biến động nhảy bậc nhanh theo tin tức và thanh lý đòn bẩy.
     - *Equities/ETF*: Bất đối xứng rõ giữa Bull (biến động thấp, tăng chậm) và Bear (biến động tăng vọt, giảm nhanh), độ rộng thị trường và khẩu vị rủi ro tín dụng.
     - *Futures/FX*: Chu kỳ lãi suất/carry, lạm phát/tăng trưởng và biến động hàng hóa theo mùa vụ.

## Bước 2: Quy Tắc Chống Look-Ahead Khi Gán Nhãn Regime
1. **Tách rạch ròi 2 mục đích sử dụng**:
   - **Ex-Post Diagnostic Regime** *(chỉ dùng phân tích hậu kiểm)*: có thể dùng để mô tả lịch sử các giai đoạn khủng hoảng/xu hướng trên báo cáo, nhưng **NEVER** được nối ngược làm đầu vào cho tín hiệu, định cỡ hay bộ lọc giao dịch.
   - **Causal Online Regime** *(được phép dùng trong chiến lược/risk)*: tại thời điểm $t$, nhãn hoặc xác suất trạng thái chỉ được tính từ tập thông tin $\mathcal{F}_t$.
2. **Các cấm kỵ bắt buộc với Causal Regime**:
   - **NEVER** dùng phân vị toàn mẫu (*full-sample quantile*), Z-score toàn mẫu, bộ lọc hai chiều (*HP-filter*, *centered MA*), hoặc phân cụm K-Means/GMM huấn luyện trên cả tập tương lai.
   - Nếu dùng **Hidden Markov Model (HMM)** hoặc mô hình xác suất trạng thái: phải ước lượng tham số theo cửa sổ mở rộng/walk-forward (*expanding/rolling refit*) và chỉ dùng **Filtered Probability** $P(S_t \mid \mathcal{F}_t)$, tuyệt đối cấm dùng **Smoothed Probability** $P(S_t \mid \mathcal{F}_T)$.
3. **Chống giật nhãn (Anti-Whipsaw & Hysteresis)**:
   - Dùng dải trễ (*hysteresis band*: ngưỡng vào khác ngưỡng ra), yêu cầu duy trì tối thiểu $k$ bar, hoặc giữ đầu ra dạng xác suất liên tục $p_t \in [0, 1]$ thay vì bước nhảy nhị phân $0/1$.

## Bước 3: Chẩn Đoán Hiệu Suất Theo Regime (Conditional Attribution)
1. Tính đầy đủ các chỉ số **Net (sau chi phí)** theo từng ô Regime (ví dụ lưới `Volatility × Trend`): tỷ trọng thời gian chiếm dụng (% bars), CAGR/Mean Return, Sharpe, MaxDD nội bộ, Hit Rate, Payoff Ratio, Turnover và Cost Drag.
2. **Kiểm định khớp giả thuyết kinh tế**:
   - Chiến lược Trend-Following phải có edge dương ở `Trending / High-Dispersion` và chấp nhận chi phí "bảo hiểm" nhỏ ở `Choppy / Range`.
   - Chiến lược Mean-Reversion phải mạnh ở `Range / Normal-Vol` và có cơ chế bảo vệ khi thị trường chuyển sang `Crisis / Strong Trend`.
   - Nếu phần lớn lợi nhuận lại xuất hiện ở chế độ **trái ngược** với lý do kinh tế ban đầu → **Cờ đỏ overfitting nghiêm trọng**.
3. **Kiểm tra độ dày mẫu & độ trễ phát hiện (*Detection Lag*)**:
   - Đảm bảo mỗi ô regime có đủ số chu kỳ độc lập (không rút ra luật giao dịch từ chỉ 1–2 sự kiện khủng hoảng đơn lẻ).
   - So sánh hiệu suất khi gắn nhãn *Ex-Post* với *Causal Online*: khoảng chênh lệch chính là **chi phí độ trễ phát hiện** — nhiều bộ lọc trông rất đẹp trên nhãn Ex-Post nhưng vô dụng khi chạy nhân quả.

## Bước 4: Kỷ Luật Sử Dụng Regime Trong Kiến Trúc Chiến Lược
1. **Ưu tiên Đa dạng hóa & Chuyển đổi Mềm (Soft Scaling) hơn Công tắc Cứng (Hard Filter)**:
   - Công tắc cứng `On/Off` dễ bị overfit ngưỡng và thường bỏ lỡ đúng đoạn lợi nhuận mạnh nhất ngay đầu pha đảo chiều.
   - Ưu tiên: (a) ghép các chiến lược bù trừ nhau theo regime ở tầng Portfolio, hoặc (b) điều tiết mềm kích thước vị thế/trọng số theo xác suất regime liên tục.
2. **Ngân sách Thử nghiệm & Ablation Bắt buộc**:
   - Mọi siêu tham số regime (cửa sổ tính vol/trend, số trạng thái, ngưỡng hysteresis) đều cộng vào Trial Budget ($N_{\text{trials}}$).
   - Chỉ chấp nhận đưa thành phần regime vào hệ thống khi vượt qua **Ablation Test** (cùng chi phí, cùng Sizing) và **Out-of-Sample / Walk-Forward** cho thấy cải thiện rõ Net Sharpe/Calmar hoặc giảm mạnh Tail Risk mà không bóp nghẹt quá mức số giao dịch.

## Bước 5: Đầu Ra Chuẩn (Regime Analysis Report)
Trả về báo cáo phân tích chế độ thị trường gồm:
1. **Định nghĩa Causal Regime**: công thức nhân quả, cửa sổ ước lượng, cơ chế chống whipsaw và phân biệt rõ phần *Causal* vs *Ex-Post*.
2. **Ma trận Hiệu suất Theo Regime**: bảng Net metrics từng trạng thái kèm % thời gian và số giai đoạn độc lập.
3. **Đánh giá Khớp Giả thuyết & Detection Lag**: đối chiếu hành vi thực tế với bản chất alpha và độ suy giảm hiệu quả từ Ex-Post sang Causal.
4. **Khuyến nghị Kiến trúc**: `GIỮ NGUYÊN KHÔNG LỌC` | `ÁP DỤNG SOFT SCALING (CÓ OOS PROOF)` | `GHÉP CHIẾN LƯỢC BÙ TRỪ Ở PORTFOLIO` | `BÁC BỎ BỘ LỌC REGIME`.
