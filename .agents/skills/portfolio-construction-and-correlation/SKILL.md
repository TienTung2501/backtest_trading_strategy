---
name: portfolio-construction-and-correlation
description: "Thiết kế cấu trúc danh mục, phân bổ vốn và phân tích tương quan cho danh mục đa tài sản hoặc đa chiến lược định lượng (portfolio construction, correlation matrix, covariance shrinkage, Risk Parity, Inverse Volatility, Hierarchical Risk Parity HRP, Instrument Diversification Multiplier IDM, tail correlation, marginal risk contribution, exposure limits). Kích hoạt khi kết hợp nhiều chiến lược/tài sản vào một danh mục, tính trọng số phân bổ, đánh giá lợi ích đa dạng hóa thực sự, hoặc xử lý rủi ro tập trung và tương quan tăng vọt khi khủng hoảng."
---

# Skill: Xây Dựng Danh Mục & Phân Tích Tương Quan

## Mục tiêu & Khi nào áp dụng
Kết hợp nhiều tài sản hoặc nhiều chiến lược thành một danh mục thống nhất tối ưu hóa lợi ích đa dạng hóa ngoài mẫu (out-of-sample), kiểm soát rủi ro tập trung ẩn và bảo toàn thanh khoản/ký quỹ trong chế độ thị trường khủng hoảng. Áp dụng khi chuyển từ nghiên cứu đơn tài sản sang danh mục đa leg/đa chiến lược hoặc khi tái cấu trúc trọng số phân bổ vốn.

## Bước 0: Self-Discovery & Gap Check (Bắt buộc)
Trước khi tính trọng số, **MUST** khảo sát codebase hiện hành và xuất bảng **Gap Analysis** so với chuẩn quỹ:
1. **Cơ chế tổng hợp danh mục**: Hệ thống hiện có tầng Portfolio Allocation độc lập (tính trọng số chung, ngân sách rủi ro, tổng phơi nhiễm) hay chỉ chạy cộng dồn các vị thế đơn lẻ?
2. **Ước lượng tương quan**: Đang dùng tương quan toàn mẫu (look-ahead!) hay nhân quả (expanding/rolling OOS)? Có shrinkage hoặc tách Normal vs Stress correlation chưa?
3. **Kiểm soát tập trung & Rebalancing**: Đã theo dõi Gross/Net Exposure, Sector/Factor Exposure, Effective Number of Bets (ENB) và chi phí tái cân bằng chưa?
4. **Đa lớp tài sản**: Có xử lý lệch lịch giao dịch giữa các thị trường và dùng chung hay tách biệt pool ký quỹ/tiền tệ cơ sở không?
- Xuất bảng `Hạng mục chuẩn | Hiện trạng codebase | Mức độ thiếu hụt (CRITICAL/MAJOR/MINOR) | Hành động đề xuất`.

## Bước 1: Đồng bộ Chuỗi Lợi nhuận & Ước lượng Hiệp phương sai Nhân quả
- **Đồng bộ thời gian không tạo tương quan giả**:
  - Tính tương quan trên chuỗi lợi nhuận đã chuẩn hóa biến động (hoặc lợi nhuận ròng theo từng chiến lược/tài sản) theo mốc UTC nhất quán.
  - Khi kết hợp thị trường lệch múi giờ (ví dụ Á – Âu – Mỹ hoặc Equities vs Crypto 24/7), **MUST** dùng lợi nhuận gộp nhiều ngày (2–3 ngày hoặc tuần) cho ước lượng tương quan nhằm tránh đánh giá thấp tương quan thực do lệch giờ đóng cửa (non-synchronous trading / Epps effect).
- **Ước lượng nhân quả & Co cụm (Causal Covariance Shrinkage)**:
  - Chỉ ước lượng ma trận tương quan/hiệp phương sai bằng dữ liệu quá khứ tính đến thời điểm tái cân bằng $t$ (**NEVER** dùng ma trận toàn mẫu).
  - Áp dụng **shrinkage** (ví dụ Ledoit-Wolf hoặc co cụm tuyến tính về tương quan trung bình $\hat{\Sigma}_{\text{shrunk}} = (1 - \alpha)\hat{\Sigma} + \alpha \Sigma_{\text{target}}$) để triệt tiêu nhiễu ước lượng và ngăn trọng số cực đoan khi số tài sản lớn so với độ dài mẫu.
- **Tách Normal-Regime vs Tail/Stress-Regime Correlation**:
  - Tính riêng ma trận tương quan trên toàn bộ giai đoạn quá khứ và trên **phân vị lỗ đuôi** (ví dụ 10% ngày/tuần xấu nhất của thị trường hoặc danh mục). Trong khủng hoảng thanh khoản, tương quan giữa các tài sản rủi ro thường nhảy vọt lên $0.70 - 0.90+$.

## Bước 2: Lựa chọn Phương pháp Phân bổ Vốn (Allocation Methodology)
Ưu tiên các phương pháp bền vững với sai số ước lượng theo thứ bậc thực chiến:
1. **Baseline & Bền vững cao**:
   - **Inverse Volatility ($w_i \propto 1/\sigma_i$)**: Đơn giản, không phụ thuộc ước lượng $\mu$ hay ma trận tương quan ồn; luôn dùng làm chuẩn đối chiếu bắt buộc.
   - **Handcrafted Grouping / Hierarchical Tree**: Nhóm tài sản/chiến lược theo bản chất kinh tế (lớp tài sản, khu vực, phong cách Trend vs Mean-Reversion) rồi phân bổ ngân sách rủi ro từ trên xuống (top-down) — cực kỳ ổn định khi mẫu ngắn.
2. **Cân bằng rủi ro có tính tương quan**:
   - **Risk Parity / Equal Risk Contribution (ERC)**: Chọn trọng số sao cho đóng góp rủi ro biên của từng thành phần bằng nhau: $w_i (\Sigma w)_i = w_j (\Sigma w)_j$.
   - **Hierarchical Risk Parity (HRP)**: Phân cụm phân cấp theo khoảng cách tương quan, sắp xếp lại ma trận và phân bổ đệ quy theo phương sai cụm — tránh nghịch đảo ma trận hiệp phương sai kém ổn định.
3. **Thận trọng với Mean-Variance Optimization (MVO / Markowitz)**:
   - Không dùng MVO thuần không ràng buộc vì cực nhạy với sai số ước lượng $\mu$ (error maximization). Nếu sử dụng, **MUST** kết hợp shrinkage, chặn biên trọng số (box constraints) và phạt turnover.

## Bước 3: Hệ số Đa dạng hóa (IDM) & Kiểm toán Tập trung Rủi ro
- **Instrument / Forecast Diversification Multiplier (IDM / FDM)**:
  $$\text{IDM} = \frac{1}{\sqrt{w^\top R_{\text{corr}} w}} \qquad \left(\text{với } \sum_i w_i = 1,\; w_i \ge 0,\; \text{các thành phần đã chuẩn hóa cùng } \sigma_{\text{target}}\right)$$
  - Dùng để phóng đại vị thế nhằm giữ biến động danh mục đúng $\sigma_{\text{target}}$ khi kết hợp các thành phần tương quan thấp (nếu các thành phần chưa có cùng $\sigma_{\text{target}}$, dùng ma trận hiệp phương sai $\Sigma$ thay cho $R_{\text{corr}}$).
  - **BẮT BUỘC đặt trần an toàn** (ví dụ $\text{IDM}_{\text{cap}} \le 2.0 - 2.5$) để danh mục không bị quá tải đòn bẩy khi tương quan tăng đột ngột trong khủng hoảng.
- **Phát hiện Đa dạng hóa Ảo (Fake Diversification Audit)**:
  - Tính **Marginal Contribution to Risk (MCR)** và tỷ trọng đóng góp rủi ro của từng tài sản/nhóm.
  - Tính **Effective Number of Bets (ENB / $N_{\text{eff}}$)** dựa trên phân rã giá trị riêng (PCA) của ma trận tương quan: nếu danh mục có 10 mã nhưng $\text{ENB} < 2.5$ (ví dụ 10 altcoin cùng chịu beta BTC, hoặc 10 cổ phiếu cùng ngành công nghệ), coi là **tập trung rủi ro nghiêm trọng**.

## Bước 4: Ràng buộc Phơi nhiễm, Tái cân bằng & Đặc thù Đa lớp Tài sản
- **Ràng buộc cứng cấp danh mục**: Max Gross Exposure, Max Net Exposure, Max Asset-Class / Sector / Factor Exposure, Max Single-Asset Risk Share và giới hạn tỷ lệ sử dụng ký quỹ hợp nhất.
- **Kỷ luật Tái cân bằng (Rebalancing Policy)**:
  - Kết hợp lịch định kỳ (tuần/tháng) với ngưỡng lệch trọng số (threshold band, ví dụ lệch $> 15\% - 20\%$ so với mục tiêu) và tính đầy đủ chi phí giao dịch/slippage của mọi lệnh tái cân bằng.
- **Đặc thù theo lớp tài sản**:
  - *Crypto 24/7*: Tương quan chéo altcoin–BTC trong pha giảm thường $> 0.85$; cần giới hạn nhóm rủi ro hệ thống (beta BTC/ETH), kiểm soát rủi ro đối tác sàn và rủi ro de-peg tài sản thế chấp.
  - *Equities / ETF*: Kiểm soát rạch ròi Market Beta, Sector/Style Factor Exposure (Size, Value, Momentum) và tính bất đối xứng chi phí mượn bán khống giữa các mã.
  - *Futures / FX*: Tận dụng hiệu quả ký quỹ chéo (cross-margin) nhưng không đánh đồng *margin thấp* với *rủi ro thấp*; quản trị phơi nhiễm ròng theo từng đồng tiền (net currency exposure) khi giao dịch nhiều cặp FX chéo.

## Bước 5: Kiểm chứng Lợi ích Đa dạng hóa OOS & Stress Test Tương quan
- **So sánh OOS với Baseline**: Phương pháp phân bổ phức tạp (ERC, HRP, MVO) chỉ được chọn nếu **vượt trội rõ ràng ngoài mẫu** so với *Equal-Weight* và *Inverse-Vol* sau khi trừ toàn bộ chi phí tái cân bằng.
- **Correlation Breakdown Stress Test**: Chạy mô phỏng kịch bản mọi cặp tương quan đồng loạt tăng thêm $+0.30$ hoặc nhảy lên $0.85$ (giữ nguyên $\text{IDM}$ đang áp dụng) để đo MaxDD, nhu cầu ký quỹ kịch bản xấu nhất và xác nhận không chạm ngưỡng thanh lý/circuit breaker.

## Đầu ra chuẩn & Tiêu chí chấp nhận
1. **Bảng Gap Analysis** của tầng Portfolio hiện tại.
2. **Ma trận Tương quan & Kiểm toán Tập trung**: Normal vs Tail correlation, PCA / ENB, tỷ trọng đóng góp rủi ro theo tài sản và nhóm nhân tố.
3. **Bảng Phân bổ & Đối chiếu OOS**: Trọng số đề xuất, IDM (trước & sau cap), so sánh Sharpe/Calmar/MaxDD/Turnover với *Equal-Weight* và *Inverse-Vol*.
4. **Kết quả Correlation Breakdown Stress Test** và Verdict: `APPROVE — WELL DIVERSIFIED` | `REVISE — TIGHTEN EXPOSURE OR IDM CAP` | `REJECT — CONCENTRATED OR OVERFIT`.

## Nguyên tắc bất biến
- **NEVER** dùng ma trận tương quan toàn mẫu (in-sample look-ahead) để tối ưu trọng số cho cả giai đoạn quá khứ.
- **NEVER** để IDM không có trần cứng hoặc nhầm lẫn *nhiều mã có tương quan cao* là *đã đa dạng hóa*.
- **MUST** ưu tiên phương pháp phân bổ đơn giản, bền vững OOS thay vì mô hình tối ưu phức tạp nhạy cảm với nhiễu.
