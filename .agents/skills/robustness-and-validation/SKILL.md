---
name: robustness-and-validation
description: "Kiểm định độ bền vững thống kê và chống overfitting cho chiến lược định lượng sau khi qua Forensic Audit (robustness validation, Walk-Forward Analysis WFA, Purged Embargoed K-Fold CV, CPCV, Probability of Backtest Overfitting PBO, Deflated Sharpe Ratio DSR, PSR, parameter plateau, block bootstrap, outlier removal, multi-regime testing). Kích hoạt khi đánh giá xem chiến lược có thật sự có edge bền vững ngoài mẫu hay chỉ do overfitting và data snooping trước khi đưa sang Paper/Live."
---

# Skill: Kiểm Định Độ Bền Vững & Chống Overfitting (Robustness & Validation)

Thiết kế và vận hành giao thức kiểm định thống kê chuẩn quỹ (**Institutional Validation Protocol**) để phân biệt giữa **alpha thật bền vững ngoài mẫu** và **ảo giác tối ưu hóa (Selection Bias Under Multiple Testing)**.

> **Điều kiện tiên quyết**: Chiến lược **MUST** đã vượt qua `backtest-forensic-audit` với trạng thái `CLEAN`. Tuyệt đối không chạy kiểm định thống kê trên một backtest còn nghi ngờ look-ahead bias hay sai sổ cái.

---

## Bước 0: Self-Discovery & Gap Check (Bắt Buộc Trước Khi Kiểm Định)

Khảo sát codebase hiện hành để xác định hạ tầng kiểm định sẵn có và ghi nhận khoảng trống (Gap) so với chuẩn quỹ:

1. **Temporal Validation Runner**: Hệ thống đã hỗ trợ Walk-Forward Analysis (anchored/rolling), Purged & Embargoed K-Fold CV, hoặc CPCV/PBO chưa?
2. **Multiple-Testing & Trial Accounting**: Có lưu đủ `N_trials` (tổng số tổ hợp/biến thể đã thử) và có hàm tính PSR/DSR điều chỉnh skewness/kurtosis không?
3. **Perturbation & Bootstrap Tools**: Đã có công cụ quét *parameter neighborhood* (±10%–20%), chạy ma trận chi phí (`1x`/`1.5x`/`2x`), block-bootstrap chuỗi return và cắt lát theo chế độ thị trường chưa?
4. **Holdout Governance**: Tập True Holdout có đang được tách biệt hoàn toàn khỏi luồng chọn mô hình không?

> **Nguyên tắc**: Hạng mục nào codebase chưa hỗ trợ sẵn → ghi rõ trong bảng Gap và thiết kế kiểm thử bổ sung độc lập (không bỏ qua cổng kiểm định bắt buộc chỉ vì công cụ chưa có sẵn).

---

## Quy Trình Kiểm Định 5 Cổng (Validation Protocol)

### Bước 1: Kiểm Soát Đa Kiểm Định & Niêm Phong Holdout (Multiple Testing & Holdout Lock)
1. **Kiểm kê `N_trials` trung thực**: Tổng hợp toàn bộ số cấu hình tham số, biến thể bộ lọc, khung thời gian và mô hình đã chạy trong lịch sử nghiên cứu của giả thuyết (kể cả những lần thử thất bại).
2. **Tính PSR & DSR (Non-Normal Adjusted)**:
   - Không dùng kiểm định t-stat chuẩn thuần túy vì chuỗi lợi nhuận tài chính có *skewness* và *fat tails* (*excess kurtosis*).
   - Tính **Probabilistic Sharpe Ratio (PSR)** và **Deflated Sharpe Ratio (DSR)** có hiệu chỉnh `N_trials`, độ dài mẫu `T`, skewness $\gamma_3$ và kurtosis $\gamma_4$.
3. **Giữ kín True Holdout**: Tuyệt đối **không mở** tập Holdout ở Bước 1–4. Holdout chỉ được chạy **1 lần duy nhất** ở Bước 5 sau khi chiến lược vượt qua toàn bộ kiểm định OOS.

### Bước 2: Kiểm Định Ngoài Mẫu Chuỗi Thời Gian (OOS Temporal Validation)
Chọn tối thiểu 1 phương pháp chính phù hợp cấu trúc dữ liệu (ưu tiên kết hợp cả 2 khi đủ dữ liệu):
1. **Walk-Forward Analysis (WFA — Anchored hoặc Rolling)**:
   - Tối ưu tham số strictly trong từng cửa sổ Train, khóa tham số và đánh giá trên cửa sổ Test nối tiếp, có **embargo/purge gap** bằng độ dài giữ lệnh tối đa nếu tín hiệu/nhãn chồng lấn.
   - Đo **WFA Efficiency** (`OOS Sharpe / IS Sharpe`), tỷ lệ cửa sổ OOS có lợi nhuận dương, và mức độ nhảy tham số giữa các cửa sổ.
2. **Combinatorial Purged Cross-Validation (CPCV) & PBO**:
   - Phù hợp đặc biệt khi lịch sử ngắn hoặc có nhiều tổ hợp chiến lược cần so sánh, giúp tạo nhiều đường dẫn OOS khác nhau mà vẫn loại bỏ rò rỉ vùng biên (*purging* + *embargo*).
   - Ước lượng **Probability of Backtest Overfitting (PBO)** — xác suất cấu hình tốt nhất trong mẫu lại rơi xuống nửa dưới ngoài mẫu.

### Bước 3: Kiểm Định Độ Nhạy Tham Số & Cấu Trúc (Sensitivity & Perturbation)
1. **Parameter Plateau (±10% đến ±20%)**:
   - Quét toàn bộ lân cận ±10% và ±20% quanh từng tham số cốt lõi (2D heatmap / sensitivity surface).
   - **Bắt buộc**: Tham số chọn phải nằm trên một **vùng cao nguyên rộng (broad plateau)** thay vì một đỉnh nhọn cô lập (*isolated spike*).
2. **Execution, Cost & Noise Stress**:
   - **Cost Matrix**: Kiểm tra OOS Net Sharpe và CAGR tại `1x`, `1.5x`, `2x` chi phí cơ sở (bao gồm holding costs theo lớp tài sản).
   - **Execution Delay & Perturbation**: Dịch trễ khớp lệnh `+1 bar` hoặc tiêm nhiễu nhỏ vào dữ liệu giá/tham số vào-ra để xác nhận tín hiệu không phụ thuộc vào điểm giá sắc cạnh giả tạo.
3. **Cross-Asset / Cross-Timeframe Transfer (nếu giả thuyết mang tính cấu trúc chung)**:
   - Chạy cùng logic (không tối ưu lại) trên các tài sản tương đương hoặc khung thời gian lân cận để kiểm chứng tính tổng quát.

### Bước 4: Phụ Thuộc Outlier, Block Bootstrap & Đa Chế Độ Thị Trường
1. **Outlier Dependency Test**:
   - Loại bỏ **Top 5% giao dịch lãi lớn nhất** (và kiểm tra riêng việc loại **Top 1% ngày tốt nhất**).
   - Với chiến lược *Mean-Reversion / Carry / Stat-Arb*: hiệu suất phải vẫn dương rõ rệt.
   - Với *Trend-Following* (đặc thù phân phối đuôi phải): nếu giảm mạnh, **MUST** chứng minh phần lợi nhuận đuôi đến từ **nhiều xu hướng độc lập trên nhiều tài sản/giai đoạn** (*structural convexity*), không phải từ 1–2 sự kiện duy nhất (*single-event luck*).
2. **Stationary / Circular Block Bootstrap**:
   - Dùng **Block Bootstrap** (chọn độ dài block tương ứng thời gian giữ lệnh / tự tương quan biến động) thay vì IID shuffle thuần để bảo toàn *autocorrelation* và *volatility clustering*.
   - Báo cáo khoảng tin cậy 95% của OOS Sharpe và phân vị `95th / 99th` của Max Drawdown.
3. **Multi-Regime Slicing (Theo Lớp Tài Sản)**:
   - Cắt lát hiệu suất qua tối thiểu **2–3 chế độ thị trường khác biệt** (Bull / Bear / Sideways-Chop; High-Vol / Low-Vol):
     - **Crypto 24/7**: Bull mania, crypto winter/bear dài hạn, và giai đoạn deleveraging/sideways thấp vol.
     - **Equities / ETF**: Secular bull, thị trường giá xuống/tăng lãi suất, và cú sốc biến động (*vol shock*).
     - **Futures / FX**: Xu hướng vĩ mô/lạm phát rõ rệt vs giai đoạn đi ngang dao động hẹp (*range-bound chop*).
   - Kiểm tra kết quả thua lỗ trong *Adverse Regime* có khớp với dự báo đã ghi trong Research Spec không.

### Bước 5: Mở Cổng True Holdout & Ra Phán Quyết Cuối (Validation Gate)
- Đối chiếu toàn bộ kết quả Bước 1–4 với bảng ngưỡng Hard Gate / Soft Gate tại [validation_thresholds.md](./references/validation_thresholds.md).
- Chỉ khi **100% Hard Gates đạt `PASS`**, mới mở tập **True Holdout** đúng **1 lần duy nhất** để ghi nhận kết quả cuối cùng.
- Ra đúng 1 trong 3 phán quyết:
  - **`PASS — READY FOR PRE-LIVE`**: Đạt toàn bộ Hard Gates trên OOS và Holdout sạch không gãy cấu trúc.
  - **`CONDITIONAL — ITERATE`**: Edge có tín hiệu thật nhưng yếu ở một khía cạnh (ví dụ: turnover cao, nhạy chi phí `2x`, hoặc thiếu cỡ mẫu) → quay lại chỉnh có kỷ luật và **cộng dồn `N_trials`**, chưa được mở lại Holdout nếu đã dùng.
  - **`REJECT — ARCHIVE`**: Vỡ ở bất kỳ Hard Gate nào (PBO cao, đỉnh tham số cô lập, chết ở Cost `2x`, gãy trên Holdout) → lưu trữ vào nhật ký thất bại để tránh lặp lại data snooping về sau.

---

## Đầu Ra Bắt Buộc (Validation Scorecard)

1. **Verdict**: `PASS — READY FOR PRE-LIVE` | `CONDITIONAL — ITERATE` | `REJECT — ARCHIVE`.
2. **Self-Discovery Gap Summary**: Công cụ validation có sẵn vs phần bổ sung độc lập.
3. **Validation Matrix**: Bảng tổng hợp `N_trials`, PSR/DSR, WFA Efficiency, PBO, Parameter Plateau %, Cost `1x`/`2x`, Top-5% Outlier Removal, Block-Bootstrap 95% CI, Regime Breakdown và kết quả True Holdout (nếu đã đủ điều kiện mở).
4. **Risk & Capacity Caveats**: Các điểm yếu cần đưa sang giám sát ở giai đoạn Paper/Live.
