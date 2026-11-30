---
trigger: model_decision
description: "Luật tách bạch kiến trúc 4 lớp trong chiến lược định lượng: Signal/Forecast, Position Sizing & Risk Engine, Portfolio Allocation và Execution Layer (strategy separation of concerns, forecast layer, independent risk engine, target position execution, ablation testing)."
---

# Rule: Tách Bạch Kiến Trúc Chiến Lược (Strategy Separation of Concerns)

## Phạm vi áp dụng
Áp dụng **bắt buộc** khi thiết kế, lập trình, tái cấu trúc hoặc review chiến lược giao dịch, bộ lọc rủi ro, mô-đun phân bổ danh mục và tầng tạo lệnh trong mọi hệ thống giao dịch định lượng.

## Quy tắc bắt buộc (MUST / NEVER)

### 1. Tách Rạch Ròi 4 Lớp Chức Năng Độc Lập
- **Lớp 1 — Signal / Forecast Layer**:
  - **MUST** chỉ tiêu thụ dữ liệu thị trường/nhân tố hợp lệ theo thời gian và xuất ra tín hiệu hoặc dự báo không thứ nguyên đã chuẩn hóa (ví dụ hướng `{-1, 0, +1}`, dự báo liên tục bị chặn biên, hoặc kỳ vọng lợi nhuận).
  - **NEVER** truy cập số dư tiền mặt, NAV/equity tài khoản, trạng thái ký quỹ hay đòn bẩy danh mục để bẻ cong logic alpha (ngoại trừ trạng thái nội tại thuần túy của tín hiệu như cooldown hoặc hysteresis).
- **Lớp 2 — Position Sizing & Risk Engine**:
  - **MUST** chịu trách nhiệm quy đổi dự báo thành vị thế mục tiêu theo thước đo rủi ro (Volatility Targeting, ATR/risk-unit, Fractional Kelly) và thực thi các hàng rào rủi ro độc lập (giới hạn đòn bẩy, giới hạn lỗ, drawdown de-risking, stop/circuit breaker).
  - **MUST** sở hữu quyền phủ quyết hoặc cắt giảm quy mô về `0` (veto/clip) độc lập mà không phải chỉnh sửa mã nguồn của lớp Signal.
- **Lớp 3 — Portfolio Allocation Layer**:
  - **MUST** kết hợp dự báo/vị thế từ nhiều tài sản và nhiều chiến lược theo ma trận tương quan, ngân sách rủi ro (Risk Parity, HRP, IDM bị chặn trần) và giới hạn phơi nhiễm tổng/ròng (gross/net, sector, factor exposure).
  - **NEVER** cộng dồn ngây thơ các vị thế đơn lẻ bỏ qua tương quan chéo và hạn mức rủi ro chung của tài khoản.
- **Lớp 4 — Execution Layer**:
  - **MUST** chuyển phần chênh lệch giữa *vị thế mục tiêu* và *vị thế hiện tại* (target-to-actual delta) thành lệnh thực thi tuân thủ tick/lot size, ngưỡng chống nhiễu giao dịch (rebalance buffer / inertia) và ràng buộc thanh khoản.

### 2. Tính Xác Định & Hợp Đồng Dữ Liệu Thuần Khiết
- **MUST** giữ lớp tạo tín hiệu có tính xác định tuyệt đối (deterministic): cùng chuỗi dữ liệu đầu vào và cùng cấu hình tham số phải cho ra đúng một chuỗi tín hiệu ở Backtest, Paper và Live.
- **MUST** tách cấu hình tham số ra khỏi mã nguồn thực thi; tiêm phụ thuộc (dependency injection) cho đồng hồ thời gian và nguồn dữ liệu.
- **NEVER** dùng trạng thái toàn cục ẩn (mutable global state), số ngẫu nhiên không cố định seed hoặc thời gian hệ thống trực tiếp trong logic tính tín hiệu.

### 3. Kỷ Luật Kiểm Định Tách Lớp (Ablation Discipline)
- **MUST** cấu trúc pipeline sao cho có thể chạy và đo đóng góp biên của từng lớp độc lập: *(1) Raw Forecast ở quy mô chuẩn hóa → (2) + Sizing & Risk Overlay → (3) + Portfolio Allocation → (4) + Execution & Costs*.
- **NEVER** trộn cứng stop-loss, quy tắc tăng giảm khối lượng theo vốn hay phí giao dịch vào bên trong hàm tạo tín hiệu khiến không thể phân biệt lợi nhuận đến từ alpha hay từ hiệu ứng đòn bẩy.

## Kiểm chứng nhanh
- [ ] Lớp Signal có hoàn toàn không phụ thuộc equity, balance, margin hay logic đặt lệnh không?
- [ ] Lớp Risk có thể clip/veto vị thế về `0` mà không sửa một dòng code nào của Signal không?
- [ ] Lớp Execution có hoạt động theo cơ chế đối chiếu vị thế mục tiêu với vị thế hiện tại (delta-based) không?
- [ ] Có thể chạy Ablation Test đo riêng hiệu năng từng lớp (Raw Signal vs +Sizing vs +Portfolio vs +Costs) không?
