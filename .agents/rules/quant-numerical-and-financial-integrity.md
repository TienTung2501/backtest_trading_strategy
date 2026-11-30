---
trigger: model_decision
description: "Luật độ chính xác toán tài chính và số học trong định lượng: chuẩn hóa năm theo lớp tài sản, lợi nhuận simple/log, drawdown mark-to-market, xử lý NaN/Inf/chia 0, phá sản, tick/lot rounding và bảo toàn sổ cái (numerical financial integrity, annualization, equity accounting)."
---

# Rule: Độ Chính Xác Toán Tài Chính & Số Học (Numerical & Financial Integrity)

## 1. Phạm vi áp dụng
Áp dụng **bắt buộc** cho mọi mô-đun tính toán chỉ số hiệu suất (*performance metrics*), kế toán đường vốn (*equity & PnL accounting*), quản trị ký quỹ/rủi ro và quy chuẩn hóa kích thước lệnh.

## 2. Quy tắc bắt buộc (MUST / NEVER)

### 2.1 Chuẩn hóa Năm theo Lớp tài sản & Tần suất (Asset-Class Annualization)
- **NEVER** mặc định cứng hằng số `252` cho mọi lớp tài sản hay mọi khung thời gian.
- **MUST** dùng đúng số kỳ mỗi năm `P` khớp với lịch giao dịch và tần suất chuỗi lợi nhuận:
  - *Equities / ETF*: `252` ngày giao dịch/năm (intraday phải nhân đúng số bar thực tế mỗi phiên giao dịch).
  - *Crypto 24/7*: `365` ngày/năm (ví dụ khung `1h` = `8760`, khung `4h` = `2190`).
  - *Futures / FX*: ~`252`–`260` ngày giao dịch/năm theo lịch giao dịch chuẩn của hợp đồng.
- **MUST** chuẩn hóa Sharpe, Sortino và Volatility bằng $\sqrt{P}$ trên chuỗi lợi nhuận theo trục thời gian đều đặn (*time-indexed returns*); **NEVER** lấy lợi nhuận theo từng lệnh (*per-trade returns*) nhân $\sqrt{252}$.

### 2.2 Toán Lợi nhuận, Đường vốn & Drawdown (Returns & Equity Math)
- **MUST** phân biệt rõ *Simple Return* ($R_t = P_t/P_{t-1}-1$, cộng tuyến tính theo tỷ trọng danh mục) và *Log Return* ($r_t = \ln(P_t/P_{t-1})$, cộng tuyến tính theo thời gian); **NEVER** cộng log return theo trọng số danh mục hoặc cộng simple return qua thời gian để tính lũy kế.
- **MUST** tính *CAGR* bằng $(E_{\text{end}}/E_{\text{start}})^{1/T_{\text{years}}} - 1$ với $T_{\text{years}}$ theo thời gian thực tế, có xử lý an toàn khi $E_{\text{end}} \le 0$ hoặc $T_{\text{years}} \le 0$.
- **MUST** tính *Max Drawdown* trên đường vốn *mark-to-market* (bao gồm *unrealized PnL*) tại mọi bar; **NEVER** chỉ tính trên *closed-trade equity* làm che giấu rủi ro nội lệnh.
- **MUST** duy trì đồng nhất thức bảo toàn vốn (*Accounting Conservation*): $\Delta \text{Equity} = \text{Realized PnL} + \Delta \text{Unrealized PnL} - \text{Fees/Slippage} - \text{Funding/Carry}$.

### 2.3 Ngoại lệ Số học, Warmup & Phá sản (Edge Cases & Bankruptcy)
- **MUST** bảo vệ mọi phép chia trước mẫu số bằng 0 hoặc gần 0 (`std == 0`, `downside_std == 0`, `max_drawdown == 0`, `gross_loss == 0`, `equity <= 0`) bằng giá trị quy ước rõ ràng (`0.0` / `NaN` / `None`); **NEVER** để `Inf` hoặc `NaN` lan truyền âm thầm.
- **MUST** xử lý trạng thái phá sản (`equity <= 0` hoặc chạm ngưỡng thanh lý): đóng/khóa vị thế và ngừng giao dịch, **NEVER** tính tỷ lệ lợi nhuận phần trăm trên nền vốn âm.
- **NEVER** dùng `fillna(0)` mù quáng lên chuỗi giá hoặc chỉ báo; **MUST** phân biệt rạch ròi `NaN` do giai đoạn khởi động (*warmup*) với `NaN` do lỗi thiếu dữ liệu.

### 2.4 Quy chuẩn Lệnh & Dấu phẩy động (Tick/Lot Precision & Float Drift)
- **MUST** làm tròn giá theo *tick size* và khối lượng theo *lot/step size* cùng kiểm tra *min notional*; với kích thước vị thế, luôn làm tròn xuống (`floor`) để không vượt hạn mức rủi ro/ký quỹ.
- **MUST** chống sai số tích lũy dấu phẩy động (*floating-point drift*) khi đối soát tiền mặt/vị thế bằng `Decimal` hoặc kiểm chứng dung sai (`isclose`) trên phương trình bảo toàn sổ cái.

## 3. Kiểm chứng nhanh
- [ ] Hệ số chuẩn hóa năm `P` khớp đúng lớp tài sản (252 / 365 / 252–260) và tần suất chuỗi lợi nhuận.
- [ ] Unit test vượt qua các ca biên: 0 lệnh, đường vốn phẳng, 100% lệnh thắng, phá sản (`equity <= 0`), và `NaN` warmup.
- [ ] Phương trình bảo toàn sổ cái khớp trong sai số cho phép tại mọi bước thời gian; Max Drawdown phản ánh *mark-to-market*.
- [ ] Mọi lệnh mô phỏng tuân thủ `tick_size`, `step_size` (`floor`) và `min_notional`.
