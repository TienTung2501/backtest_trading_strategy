---
name: signal-and-forecast-engineering
description: "Thiết kế, chuẩn hóa và kiểm định chất lượng tín hiệu giao dịch thành dự báo không thứ nguyên chuẩn quỹ định lượng (signal and forecast engineering, stationarity, volatility normalization, causal z-score, fractional differentiation, forecast scaling E[|f|]=10, forecast capping ±20, forecast combination, Forecast Diversification Multiplier FDM, Information Coefficient IC, ICIR, signal decay, turnover hygiene, ablation). Kích hoạt khi xây dựng alpha mới, tinh chỉnh tín hiệu thô, kết hợp nhiều rule giao dịch hoặc chuẩn hóa đầu vào từ lớp Signal sang lớp Position Sizing."
---

# Skill: Kỹ Thuật Tín Hiệu & Chuẩn Hóa Dự Báo (Signal & Forecast Engineering)

Mục tiêu: Biến đổi ý tưởng alpha thô thành **Scaled Forecast** không thứ nguyên, liên tục, nhân quả, bị chặn biên an toàn và có hiệu quả sau chi phí — tách bạch hoàn toàn khỏi lớp Position Sizing, Risk Engine và Portfolio Allocation.

## Bước 0: Self-Discovery & Gap Check (Bắt Buộc Trước Khi Làm)
1. Tự khảo sát mã nguồn dự án hiện hành để xác định: *Feature Engineering Pipeline*, *Signal/Forecast Generator* và hợp đồng dữ liệu truyền sang *Position Sizing & Risk Layer*.
2. Lập bảng đối chiếu **Khoảng trống (Gap)** so với chuẩn ngành:
   - Lớp Signal hiện có đang trộn lẫn quy mô vốn, stop-loss, hay giới hạn đòn bẩy vào trong hàm sinh tín hiệu không?
   - Tín hiệu đầu ra đang là nhị phân cứng `{-1, 0, +1}` (gây turnover và trượt giá cao) hay dự báo liên tục có chuẩn hóa độ lớn?
   - Các tín hiệu thành phần có được chuẩn hóa về cùng thang đo ($\mathbb{E}[|f|]$ đồng nhất) và chặn biên trước khi cộng gộp không?

## Bước 1: Tiền Xử Lý Đặc Trưng & Tính Dừng (Stationarity & Causal Normalization)
1. **Chống chuỗi không dừng (Non-Stationarity)**:
   - **NEVER** đưa trực tiếp mức giá tuyệt đối thô vào tín hiệu có ngưỡng cố định (giá thay đổi hàng chục lần qua năm tháng làm hỏng hoàn toàn tính bất biến quy mô).
   - Chuyển sang đại lượng bất biến quy mô: *log-return*, chênh lệch giá chuẩn hóa theo biến động ($\Delta P_t / \sigma_t$), *Causal Z-score* (rolling/expanding mean & std), *Causal Percentile Rank*, hoặc *Fractional Differentiation* ($d \in (0, 1)$) khi cần cân bằng giữa tính dừng và trí nhớ dài hạn.
2. **Nhân quả & Chống ngoại lai**:
   - Mọi thống kê chuẩn hóa (mean, std, volatility, quantile, hệ số hồi quy) **MUST** tính trên tập thông tin $\le t$.
   - Áp dụng winsorization/clipping nhân quả trên feature thô để một cú sốc đơn lẻ không làm méo toàn bộ cửa sổ chuẩn hóa.
3. **Đặc thù theo lớp tài sản**:
   - **Crypto 24/7**: Tách bạch tín hiệu động lượng giá (*price momentum*) khỏi tín hiệu *funding/basis carry*; cẩn trọng với phân phối đuôi rất dày (*fat tails*) khi dùng Z-score.
   - **Equities/ETF**: Với chiến lược tương đối (*cross-sectional*), chuẩn hóa trung lập thị trường/ngành (*sector/beta neutralization*) trên đúng vũ trụ Point-in-Time để tránh ngộ nhận beta thị trường là alpha.
   - **Futures/FX**: Tách rõ tín hiệu xu hướng trên chuỗi *Back-Adjusted* khỏi tín hiệu *Roll Yield / Interest Rate Carry* tính từ cấu trúc kỳ hạn (*term structure*).

## Bước 2: Quy Chuẩn Hóa Dự Báo (Forecast Scaling & Capping)
Áp dụng chuẩn định lượng có hệ thống (*Systematic Trading / Carver Standard*) để mọi tín hiệu đều nói chung một ngôn ngữ:
1. **Ưu tiên Dự báo Liên tục (Continuous Forecast)**:
   - Độ lớn dự báo phản ánh mức độ tin cậy (*conviction*) đã điều chỉnh theo rủi ro (ví dụ tín hiệu breakout hoặc EWMAC chia cho biến động giá $\sigma_t$), giúp giảm mạnh hiệu ứng *whipsaw* và turnover so với tín hiệu nhị phân cứng.
2. **Chuẩn hóa độ lớn ($\mathbb{E}[|f|]$ đồng nhất) và Chặn biên đối xứng**:
   $$f_t^{\text{scaled}} = \text{clip}\!\left(\text{raw\_signal}_t \times s_{\text{forecast}},\; -F_{\max},\; +F_{\max}\right)$$
   - Thang chuẩn khuyến nghị: $\mathbb{E}[|f|] \approx 10$ và trần đối xứng $F_{\max} = 20$ (với $f=0$ là trung lập, $|f|=10$ là vị thế mục tiêu trung bình 1 đơn vị rủi ro, $|f|=20$ là mức tin cậy tối đa $2\times$). Có thể dùng thang tương đương ($\mathbb{E}[|f|]=1$, trần $\pm 2$) miễn là **nhất quán toàn hệ thống**.
   - **Ước lượng Forecast Scalar ($s_{\text{forecast}}$) nhân quả**: ước lượng gộp (*pooled*) trên các tài sản cùng lớp bằng cửa sổ mở rộng (*expanding*) hoặc cố định trước từ tập đào tạo/nguyên lý toán học — **NEVER** dùng giá trị trung bình toàn bộ tương lai để scale ngược về quá khứ.
   - Kiểm tra độ lệch trung bình ($\mathbb{E}[f] \approx 0$ cho tín hiệu đối xứng Long/Short; nếu cố tình có bias theo chiều dài hạn thì phải khai báo tường minh trong giả thuyết).

## Bước 3: Kết Hợp Đa Tín Hiệu & Hệ Số Đa Dạng Hóa Dự Báo (FDM)
1. **Chọn lựa & Phân bổ trọng số Sub-Forecasts ($w_i$)**:
   - Chỉ kết hợp các tín hiệu có cơ chế kinh tế bổ trợ nhau (ví dụ: Fast/Medium/Slow Trend, Breakout, Carry, Mean-Reversion) với $\sum w_i = 1, w_i \ge 0$.
   - Kiểm tra ma trận tương quan giữa các sub-forecasts: nếu hai rule có tương quan $\rho > 0.85$, xem xét gộp nhóm hoặc chia đôi trọng số thay vì đếm trùng (*double counting*).
2. **Áp dụng Forecast Diversification Multiplier (FDM)**:
   - Khi tổ hợp nhiều dự báo không tương quan hoàn hảo, độ lớn trung bình của dự báo tổng hợp giảm xuống dưới 10; cần nhân thêm FDM để khôi phục đúng mục tiêu rủi ro:
     $$\text{FDM} = \min\!\left(\frac{1}{\sqrt{w^\top R_f w}},\; \text{FDM}_{\max}\right), \qquad f_t^{\text{comb}} = \text{clip}\!\left(\text{FDM} \sum_i w_i f_{i,t}^{\text{scaled}},\; -20,\; +20\right)$$
   - Ma trận tương quan $R_f$ giữa các sub-forecasts (đã chuẩn hóa cùng thang $\mathbb{E}[|f|]$ với $\sum_i w_i = 1$) được ước lượng nhân quả có làm mượt/shrinkage (chặn các phần tử âm bất thường về $0$ để tránh thổi phồng đòn bẩy ảo); giữ trần an toàn $\text{FDM}_{\max} \le 2.5$.

## Bước 4: Kiểm Định Chất Lượng Tín Hiệu Độc Lập & Vệ Sinh Turnover
Thực hiện kiểm định **riêng tầng Signal** (trước khi tối ưu Risk/Portfolio) để xác minh tín hiệu thực sự có sức dự báo:
1. **Information Coefficient (IC) & ICIR**:
   - Tính *Rank IC* (Spearman correlation) giữa $f_t$ và lợi nhuận kỳ tới $r_{t \to t+h}$ (đã chuẩn hóa vol nếu so chéo nhiều tài sản), kèm $\text{ICIR} = \overline{\text{IC}} / \sigma_{\text{IC}}$ và tỷ lệ kỳ có $\text{IC} > 0$.
   - Vẽ **Signal Decay Curve** qua nhiều chân trời $h$ (ví dụ 1, 3, 5, 10, 20, 60 bars) để xác nhận thời gian sống (*half-life*) của tín hiệu khớp với tần suất giao dịch.
2. **Tính đơn điệu theo phân vị (Quantile Monotonicity)**:
   - Chia forecast thành 5 hoặc 10 nhóm (quintiles/deciles); lợi nhuận kỳ tới trung bình cần tăng dần tương đối đơn điệu từ nhóm thấp nhất lên nhóm cao nhất (tránh tín hiệu chỉ trúng ở 1 nhóm dị biệt).
3. **Vệ sinh Turnover & Chi phí ước tính của Forecast**:
   - Đo mức thay đổi trung bình hàng năm của forecast ($\text{Annualized Forecast Turnover}$) và ước lượng tỷ lệ `Estimated Cost Drag / Standalone Gross Edge`.
   - Nếu tín hiệu quá nhiễu khiến chi phí ăn mất $> 30\text{–}40\%$ lợi nhuận gộp: tăng chân trời/smoothing hoặc chuyển sang dùng *Position Inertia / Rebalance Buffer* ở tầng Sizing thay vì vá thêm bộ lọc phức tạp.
4. **Signal Ablation**: So sánh từng rule đơn lẻ (*standalone*) với tổ hợp; chỉ giữ rule mới nếu đóng góp biên dương vào Net Sharpe hoặc giảm tương quan rủi ro trong Out-of-Sample.

## Bước 5: Đầu Ra Chuẩn (Signal Engineering Specification)
Trả về bản hồ sơ kỹ thuật của Forecast gồm:
1. **Công thức & Hợp đồng giao diện**: định nghĩa nhân quả, danh sách tham số (đếm vào $N_{\text{trials}}$), thang đo ($\mathbb{E}[|f|], [-F_{\max}, +F_{\max}]$).
2. **Thống kê phân phối & Vệ sinh**: $\mathbb{E}[|f|]$, $\mathbb{E}[f]$, % thời gian chạm trần $\pm F_{\max}$, autocorrelation, half-life và forecast turnover.
3. **Bằng chứng sức dự báo**: bảng Rank IC / ICIR, Signal Decay Curve, Quantile Monotonicity và ma trận tương quan sub-forecasts + giá trị FDM.
4. **Phán quyết**: `APPROVE FOR SIZING LAYER` | `REVISE (SMOOTH / RESCALE / PRUNE)` | `REJECT`.
