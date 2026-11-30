---
trigger: model_decision
description: "Luật kỷ luật thống kê, chống Overfitting, chống Data Snooping và Multiple Testing Bias trong nghiên cứu & kiểm định chiến lược (statistical rigor, Walk-Forward Analysis, CPCV, Deflated Sharpe Ratio, PBO, parameter plateau, out-of-sample hygiene)."
---

# Rule: Kỷ Luật Thống Kê & Chống Overfitting (Statistical Rigor)

## 1. Phạm vi áp dụng
Áp dụng **bắt buộc** trong toàn bộ vòng đời thiết kế giả thuyết alpha, tối ưu hóa tham số, lựa chọn mô hình, kiểm định Out-of-Sample (OOS) và ra quyết định duyệt chiến lược.

## 2. Quy tắc bắt buộc (MUST / NEVER)

### 2.1 Giả thuyết Trước & Kỷ luật Holdout (Hypothesis-First & OOS Hygiene)
- **MUST** tuyên bố rõ giả thuyết kinh tế/vi cấu trúc (*economic rationale*), không gian tham số và tiêu chí Pass/Fail **trước khi** chạy tối ưu hóa.
- **NEVER** tinh chỉnh tham số lặp đi lặp lại dựa trên kết quả tập *Out-of-Sample / Holdout* rồi vẫn báo cáo đó là OOS. Mọi lần nhìn vào Holdout để sửa chiến lược đều làm nhiễm bẩn tập kiểm chứng (*holdout leakage*).

### 2.2 Chống Thiên lệch Đa kiểm định (Multiple Testing & Selection Bias)
- **MUST** ghi nhận trung thực tổng số thử nghiệm (`N_trials`: số biến thể logic, tập feature và tổ hợp tham số đã quét).
- **NEVER** báo cáo Sharpe/Return cao nhất từ một lưới tìm kiếm mà không hiệu chỉnh bậc tự do chọn lọc.
- **MUST** đánh giá ý nghĩa thống kê bằng công cụ điều chỉnh đa kiểm định chuẩn ngành: *Deflated Sharpe Ratio (DSR)*, *Probabilistic Sharpe Ratio (PSR)*, *White's Reality Check / SPA*, hoặc kiểm soát *False Discovery Rate (Benjamini-Hochberg)*.

### 2.3 Kiểm định Xuyên thời gian & Độ bền Tham số (Temporal & Parameter Robustness)
- **MUST** kiểm định ngoài mẫu bằng *Walk-Forward Analysis (WFA)* (rolling/expanding) và/hoặc *Combinatorial Purged Cross-Validation (CPCV)* kèm *Probability of Backtest Overfitting (PBO)*.
- **MUST** chọn tham số nằm giữa **vùng phẳng hiệu suất** (*parameter plateau*): nhiễu động ±10%–20% quanh tham số cốt lõi không làm lợi nhuận/Sharpe sụp đổ đột ngột; **NEVER** chọn "đỉnh nhọn cô lập" (*isolated spike*).
- **MUST** kiểm soát bậc tự do (*degrees of freedom*): giữ số tham số tự do tối giản và đảm bảo tối thiểu ~20–30 giao dịch độc lập trên mỗi tham số được tối ưu.

### 2.4 Cỡ mẫu, Đuôi phân phối & Bao phủ Chế độ Thị trường (Regime Coverage)
- **NEVER** kết luận chiến lược có alpha bền vững khi cỡ mẫu quá nhỏ (< 30 giao dịch với chiến lược tần suất thấp; < 100 giao dịch với tần suất trung bình/cao) hoặc chỉ kiểm thử trên một giai đoạn thuận lợi duy nhất.
- **MUST** kiểm tra độ nhạy ngoại lệ (*outlier dependency*: hiệu suất khi loại bỏ top 5% lệnh lãi nhất), phân phối bậc cao (*Skewness, Excess Kurtosis*) và khoảng tin cậy bằng *Block-Bootstrap* (bảo toàn tương quan chuỗi).
- **Bao phủ đa chế độ theo lớp tài sản**:
  - *Crypto 24/7*: **MUST** phủ ít nhất cả chu kỳ tăng nóng (*bull*) và sụp đổ/tích lũy kéo dài (*bear/winter*) có đuôi dày (*fat tails*).
  - *Equities / ETF*: **MUST** phủ nhiều chu kỳ biến động và lãi suất (low-vol bull + crash/high-vol drawdown).
  - *Futures / FX*: **MUST** phủ cả giai đoạn có xu hướng mạnh (*trending*) lẫn đi ngang nhiễu (*choppy/mean-reverting*).

## 3. Kiểm chứng nhanh
- [ ] Có tài liệu giả thuyết & tiêu chí duyệt trước khi quét tham số, kèm nhật ký `N_trials`.
- [ ] Tập Holdout cuối cùng chỉ được mở **đúng 1 lần** sau khi đóng băng logic & tham số.
- [ ] Đã kiểm tra *WFA / CPCV*, *DSR / PSR*, vùng phẳng tham số (±15%) và kết quả khi bỏ top 5% giao dịch.
- [ ] Cỡ mẫu đủ lớn và lịch sử bao phủ đa chế độ thị trường đúng với lớp tài sản.
