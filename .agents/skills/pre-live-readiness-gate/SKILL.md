---
name: pre-live-readiness-gate
description: "Cổng kiểm duyệt Go/No-Go bắt buộc trước khi đưa chiến lược định lượng từ nghiên cứu sang Paper/Shadow hoặc từ Paper sang Live tiền thật (pre-live readiness gate, go no-go checklist, research-live parity, shadow paper trading, chaos failure drills, pre-trade risk controls, fail-closed kill-switch, idempotent orders, state reconciliation, staged capital ramp-up canary). Kích hoạt trước mọi lần triển khai chiến lược mới lên môi trường thật, nâng quy mô vốn lớn, hoặc bật lại hệ thống sau sự cố hay thay đổi kiến trúc thực thi."
---

# Skill: Cổng Kiểm Duyệt Sẵn Sàng Live (Pre-Live Readiness Gate)

Mục tiêu: Đóng vai trò **cổng chặn cuối cùng (Go / No-Go Gate)** nhằm đảm bảo chỉ những chiến lược đã chứng minh xong độ bền thống kê, đạt đồng nhất tuyệt đối giữa Nghiên cứu – Mô phỏng – Thực thi và có đủ tầng bảo vệ kỹ thuật/rủi ro mới được phép chạm tới tiền thật.

## Bước 0: Self-Discovery & Gap Check (Bắt Buộc Trước Khi Làm)
1. Tự khảo sát mã nguồn và cấu hình vận hành của dự án hiện hành để xác định: *Live/Paper Execution Gateway*, *Pre-Trade Risk Controls*, *State Reconciler*, *Kill-Switch / Circuit Breaker*, *Secret & Config Management* và *Alerting / Audit Logging*.
2. Phân loại ngay mọi lỗ hổng an toàn thành **Hard Blocker** nếu thiếu:
   - Chế độ mặc định có an toàn (`dry_run` / `paper`) hay có nguy cơ đặt lệnh thật do quên cờ cấu hình?
   - Có lớp *Pre-Trade Risk Controls* độc lập chặn lệnh vượt hạn mức (fat-finger, đòn bẩy, price collar, rate-limit, stale-data guard) không?
   - Có `client_order_id` lũy đẳng (idempotent), đối soát vị thế từ sàn/broker (*source of truth*) và cơ chế *Fail-Closed Kill-Switch* không?
3. Nếu còn bất kỳ **Hard Blocker** nào chưa khắc phục → dừng ngay với phán quyết `NO-GO`, không thỏa hiệp.

## Bước 1: Kiểm Duyệt Hồ Sơ Bằng Chứng Nghiên Cứu (Research & Validation Evidence)
Xác nhận chiến lược đã có đầy đủ bằng chứng `PASS` bằng văn bản/artifact cho toàn bộ chuỗi trước đó (thiếu 1 mắt xích → `NO-GO`):
1. **Pre-Registered Alpha Spec**: Giả thuyết kinh tế rõ ràng, tập tham số cố định, không còn mở rộng tìm kiếm sau khi xem Holdout.
2. **Backtest Forensic Audit**: `0` look-ahead/leakage, lợi nhuận **Net** dương rõ rệt sau chi phí $1\times$ và vẫn trụ được ở stress chi phí $2\times$, sổ cái bảo toàn.
3. **Robustness & Validation**: Đạt chuẩn Out-of-Sample (Walk-Forward / CPCV), kiểm soát Multiple Testing (DSR/PBO), nằm trên vùng cao nguyên tham số (*parameter plateau*) và qua kiểm định đa chế độ thị trường.
4. **Risk & Portfolio Fit**: Đã chốt công thức Sizing/Risk Engine, giới hạn đòn bẩy/MaxDD và mức tương quan/đóng góp rủi ro vào danh mục tổng.

## Bước 2: Kiểm Định Đồng Nhất Nghiên Cứu – Mô Phỏng – Live (Research–Live Parity)
1. **Golden Parity Replay Test**:
   - Đưa cùng một lát cắt dữ liệu lịch sử (bao gồm cả phiên bình thường, nến biến động mạnh và khoảng trống dữ liệu) qua **Backtest Engine** và **Live/Paper Decision Pipeline**.
   - Yêu cầu sai lệch bằng **0** về tín hiệu, dự báo chuẩn hóa, vị thế mục tiêu và quy tắc làm tròn (*tick size*, *lot size*, *min notional*).
2. **Kiểm tra Sai lệch Ẩn (Subtle Parity Traps)**:
   - Xác minh đồng bộ múi giờ UTC, thời điểm kích hoạt sau khi nến thực sự đóng (*bar-close confirmation + buffer*), đúng loại giá (*Mark / Last / Mid / Adjusted*) và cùng độ dài cửa sổ warm-up chỉ báo.

## Bước 3: Chạy Thử Shadow / Paper Trading & Diễn Tập Sự Cố (Chaos & Recovery Drills)
1. **Giai đoạn Shadow / Paper liên tục**:
   - Không nhảy thẳng từ backtest lên tiền thật. Chiến lược phải chạy Shadow/Paper đủ dài để kiểm chứng vận hành thực tế: *Intraday* tối thiểu 2–4 tuần (hoặc $\ge 30\text{–}50$ chu kỳ giao dịch); *Daily/Swing* tối thiểu 4–8 tuần (kiểm chứng đủ vòng đời cập nhật dữ liệu, rollover/funding, chuyển ngày UTC và khởi động lại).
   - So sánh trực tiếp **Paper Log vs Backtest Replay** trên cùng khoảng thời gian chạy thử: mọi sai lệch quyết định chưa giải thích được đều là `NO-GO`.
2. **Diễn tập Sự cố Bắt buộc (Failure & Recovery Drills trên Dry-Run / Testnet)**:
   - **Mất kết nối / API Timeout / HTTP 429**: Hệ thống retry có backoff, không gửi trùng lệnh nhờ `client_order_id` lũy đẳng.
   - **Partial Fill & Order Rejection**: Xử lý đúng phần đã khớp và không lặp vô hạn lệnh bị từ chối.
   - **Crash & Restart giữa lúc đang giữ vị thế**: Khởi động lại phải đồng bộ vị thế/số dư/lệnh mở từ sàn làm *source of truth* trước khi tính chu kỳ mới.
   - **Stale / Corrupted Market Data**: Khi feed bị trễ hoặc vi phạm bất biến OHLCV, hệ thống phải tự động chặn mở vị thế mới (*fail-closed*) và phát cảnh báo.
   - **Kill-Switch Drill**: Kiểm thử thực tế cả kích hoạt thủ công lẫn tự động (chạm Daily Loss / Hard DD Limit): hủy lệnh mở, chuyển trạng thái an toàn và khóa đặt lệnh mới cho tới khi được mở khóa có chủ đích.

## Bước 4: Thẩm Định Bảng Kiểm Go/No-Go & Đặc Thù Lớp Tài Sản
1. Đọc và điền đầy đủ từng hạng mục trong bảng kiểm chuẩn tại [go_no_go_checklist.md](./resources/go_no_go_checklist.md).
2. **Kiểm tra vận hành theo lớp tài sản**:
   - **Crypto 24/7**: API key chỉ cấp quyền giao dịch (cấm quyền rút tiền/transfer), IP whitelist, giám sát tỷ lệ ký quỹ/giá thanh lý, Funding Rate cực đoan và cơ chế cảnh báo 24/7.
   - **Equities / ETF**: Kiểm tra quy tắc ký quỹ/PDT, xử lý *trading halts / LULD*, cập nhật *corporate actions* (split/dividend) trước giờ mở phiên và kiểm tra *short locate / borrow fee* nếu có bán khống.
   - **Futures / FX**: Quy trình *contract roll* tự động hoặc cảnh báo sớm trước ngày thông báo giao nhận đầu tiên (*First Notice Day*), biên độ ký quỹ duy trì (*maintenance margin buffer*) và kiểm soát rủi ro gap cuối tuần.

## Bước 5: Kế Hoạch Tăng Vốn Từng Bước (Canary Ramp-Up) & Phán Quyết Cuối
1. **Không bao giờ cấp 100% vốn ngay ngày đầu**: Áp dụng lộ trình tăng vốn theo nấc có điều kiện:
   - **Giai đoạn 1 — Canary Live (5%–10% vốn mục tiêu)**: Xác minh khớp lệnh thật, phí/trượt giá thực tế (*Implementation Shortfall*) và đối soát sổ cái.
   - **Giai đoạn 2 — Scale-Up (25% → 50% → 100%)**: Chỉ nâng bậc khi Drift thực tế so với Paper/Backtest nằm trong ngưỡng chấp nhận và `0` sự cố nghiêm trọng (*SEV-1/SEV-2*) trong mỗi giai đoạn.
2. Trả về **Hồ sơ Phê duyệt Pre-Live** gồm bảng kiểm [go_no_go_checklist.md](./resources/go_no_go_checklist.md) đã điền đủ bằng chứng và phán quyết rõ ràng:
   - **`GO — CANARY LIVE`** (kèm hạn mức vốn khởi điểm & lịch rà soát),
   - **`CONDITIONAL — EXTEND PAPER / FIX REQUIRED ITEMS`**, hoặc
   - **`NO-GO — HARD BLOCKER PRESENT`**.
