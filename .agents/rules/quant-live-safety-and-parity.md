---
trigger: model_decision
description: "Luật an toàn giao dịch thực tế và đồng nhất Nghiên cứu – Mô phỏng – Live (live trading safety, research-live parity, dry-run default, pre-trade risk limits, idempotent client_order_id, state reconciliation, fail-closed kill-switch, execution drift)."
---

# Rule: An Toàn Vận Hành Live & Đồng Nhất Nghiên Cứu–Live (Live Safety & Parity)

## Phạm vi áp dụng
Áp dụng **bắt buộc** khi thiết kế, kiểm thử hoặc vận hành paper trading, live execution gateway, quản lý trạng thái lệnh/vị thế, hệ thống cảnh báo/kill-switch và khi đưa chiến lược từ nghiên cứu sang vốn thật.

## Quy tắc bắt buộc (MUST / NEVER)

### 1. Đồng Nhất Nghiên Cứu – Paper – Live (Research–Live Parity)
- **MUST** tái sử dụng chung một cài đặt logic tạo tín hiệu, chuẩn hóa dữ liệu và tính kích thước vị thế xuyên suốt Backtest, Paper và Live.
- **MUST** chạy kiểm thử đối chiếu (golden parity test) xác nhận chuỗi tín hiệu và vị thế mục tiêu giữa môi trường Backtest và Paper/Live khớp 100% trên cùng tập dữ liệu lịch sử trước khi cấp vốn.
- **NEVER** viết lại chiến lược thành một bản sao thủ công riêng cho Live mà không có cơ chế tự động kiểm chứng tương đương.

### 2. An Toàn Mặc Định & Bảo Mật Quyền Truy Cập
- **MUST** đặt chế độ mặc định là `dry_run` / `paper` / `testnet`; việc bật gửi lệnh thật đòi hỏi xác nhận tường minh ở cấu hình môi trường tách biệt.
- **MUST** áp dụng nguyên tắc đặc quyền tối thiểu cho khóa API sàn/broker (chỉ cho phép đọc & giao dịch trên tài khoản/tài sản chỉ định, vô hiệu hóa quyền rút tiền/chuyển khoản).
- **NEVER** lưu cứng, commit, in ra log hay đưa API key/secret vào mã nguồn, cấu hình nghiên cứu hoặc báo cáo sự cố.

### 3. Phòng Vệ Trước Giao Dịch (Pre-Trade Risk Controls)
- **MUST** cài đặt cổng kiểm tra trước lệnh (pre-trade guard) độc lập với chiến lược để chặn cứng: khối lượng lệnh tối đa (fat-finger cap), giá trị danh nghĩa tối đa, giới hạn đòn bẩy tổng/ròng, biên độ lệch giá cho phép (price collar), tốc độ gửi lệnh tối đa (rate limit) và ngưỡng độ tươi dữ liệu (stale-data guard).
- **NEVER** cho phép chiến lược tự tắt hoặc vượt qua (bypass) các giới hạn an toàn của cổng thực thi.

### 4. Tính Lũy Đẳng & Đối Soát Trạng Thái (Idempotency & Reconciliation)
- **MUST** gán mã lệnh xác định (deterministic `client_order_id`) cho mọi yêu cầu gửi lệnh nhằm ngăn đặt trùng khi mạng chập chờn, timeout hoặc khởi động lại tiến trình.
- **MUST** coi trạng thái từ sàn/broker là **nguồn chân lý (source of truth)**: khi khởi động, sau mất kết nối hoặc theo chu kỳ định kỳ, phải đối soát (reconcile) vị thế, số dư, ký quỹ và lệnh mở trước khi phát sinh quyết định mới.
- **NEVER** chỉ tin vào bộ nhớ cục bộ trong RAM để suy luận vị thế hiện tại sau lỗi mạng hoặc crash.

### 5. Nguyên Tắc Fail-Closed, Kill-Switch & Giám Sát Drift
- **MUST** vận hành theo nguyên tắc **fail-closed**: khi dữ liệu bị cũ/thiếu, lệch đối soát vượt ngưỡng, API lỗi kéo dài, hoặc chạm giới hạn lỗ ngày/MaxDD → lập tức chặn mở vị thế mới (hoặc kích hoạt quy trình giảm rủi ro/đóng an toàn) và phát cảnh báo.
- **MUST** ghi nhật ký cấu trúc đầy đủ (timestamp UTC, dữ liệu đầu vào, dự báo, vị thế mục tiêu, lệnh gửi, giá khớp, phí, trượt giá) để theo dõi liên tục *Implementation Shortfall* và *Live-vs-Paper Drift*.

## Kiểm chứng nhanh
- [ ] Môi trường mặc định là `dry_run`/`paper` và API key đã khóa quyền rút tiền, không xuất hiện trong code/log?
- [ ] Logic Signal/Sizing ở Live có dùng chung mã nguồn và đã qua golden parity test với Backtest không?
- [ ] Pre-trade guard có chặn fat-finger, đòn bẩy, price collar, rate limit và stale data độc lập với chiến lược không?
- [ ] Mọi lệnh có `client_order_id` lũy đẳng, có cơ chế reconcile từ sàn và fail-closed kill-switch khi lệch/lỗi không?
