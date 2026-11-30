# Bảng Kiểm Phê Duyệt Go / No-Go Trước Khi Live (Pre-Live Readiness Checklist)

> **Nguyên tắc cổng chặn**: Bất kỳ mục `HARD BLOCKER` nào có trạng thái `FAIL` hoặc chưa có bằng chứng xác minh → tự động phán quyết **`NO-GO`**. Mọi mục `REQUIRED` chưa đạt phải có kế hoạch khắc phục rõ thời hạn trước khi nâng vốn vượt mức Canary.

## Thông Tin Chiến Lược & Đợt Triển Khai
- **Tên chiến lược / Phiên bản (Commit / Release Tag)**: `<Điền thông tin>`
- **Lớp tài sản & Thị trường**: `<Crypto 24/7 | Equities/ETF | Futures/FX>` — `<Sàn / Broker>`
- **Giai đoạn triển khai**: `<Shadow/Paper | Canary Live (5-10%) | Scale-Up (25%/50%/100%)>`
- **Ngày thẩm định (UTC)** & **Người thẩm định**: `<YYYY-MM-DD>` / `<Tên / Vai trò>`

---

## A. Bằng Chứng Nghiên Cứu & Kiểm Định (Research & Validation Evidence)

| Mã | Hạng mục kiểm tra | Mức độ | Trạng thái | Bằng chứng xác minh |
| :--- | :--- | :---: | :---: | :--- |
| A1 | Có Pre-Registered Alpha Spec (giả thuyết kinh tế, tham số khóa cứng, Trial Budget) | `HARD BLOCKER` | `[ ] PASS / FAIL` | `<Link spec>` |
| A2 | Đã qua Backtest Forensic Audit (0 look-ahead, Net sau chi phí 1× & trụ vững ở 2×) | `HARD BLOCKER` | `[ ] PASS / FAIL` | `<Link audit report>` |
| A3 | Đã qua Robustness & Validation (WFA/CPCV, DSR/PBO, parameter plateau, đa regime) | `HARD BLOCKER` | `[ ] PASS / FAIL` | `<Link validation>` |
| A4 | Đã kiểm định Sizing, Risk Engine & tương quan danh mục (MCR, tail stress) | `REQUIRED` | `[ ] PASS / FAIL` | `<Link portfolio/risk>` |

## B. Đồng Nhất Nghiên Cứu – Mô Phỏng – Live (Research–Live Parity)

| Mã | Hạng mục kiểm tra | Mức độ | Trạng thái | Bằng chứng xác minh |
| :--- | :--- | :---: | :---: | :--- |
| B1 | Golden Parity Replay: tín hiệu & target position khớp 100% giữa Backtest và Live Pipeline | `HARD BLOCKER` | `[ ] PASS / FAIL` | `<Test log / diff=0>` |
| B2 | Dùng chung mã nguồn logic quyết định (không viết lại thủ công bản thứ hai cho Live) | `HARD BLOCKER` | `[ ] PASS / FAIL` | `<Code audit ref>` |
| B3 | Nhất quán UTC, bar-close trigger timing, warm-up lookback và loại giá (Mark/Last/Adjusted) | `HARD BLOCKER` | `[ ] PASS / FAIL` | `<Config / test>` |
| B4 | Hoàn thành Shadow/Paper liên tục đạt thời lượng tối thiểu & đối soát khớp Backtest Replay | `HARD BLOCKER` | `[ ] PASS / FAIL` | `<Paper duration & diff>` |

## C. Kiểm Soát Rủi Ro Tiền Giao Dịch & Kill-Switch (Pre-Trade Risk & Safety)

| Mã | Hạng mục kiểm tra | Mức độ | Trạng thái | Bằng chứng xác minh |
| :--- | :--- | :---: | :---: | :--- |
| C1 | Chế độ mặc định là `dry_run` / `paper`; bật Live thật yêu cầu xác nhận tường minh | `HARD BLOCKER` | `[ ] PASS / FAIL` | `<Config check>` |
| C2 | Có Pre-Trade Limits độc lập: max order notional, max position, max leverage, price collar | `HARD BLOCKER` | `[ ] PASS / FAIL` | `<Unit/drill test>` |
| C3 | Có Order Rate-Limit (chống vòng lặp spam lệnh) và Stale-Data Guard (khóa khi feed trễ) | `HARD BLOCKER` | `[ ] PASS / FAIL` | `<Drill log>` |
| C4 | Đã diễn tập **Fail-Closed Kill-Switch** (tự động khi chạm Daily/Max DD & kích hoạt thủ công) | `HARD BLOCKER` | `[ ] PASS / FAIL` | `<Drill timestamp UTC>` |

## D. Thực Thi, Lũy Đẳng & Đối Soát Trạng Thái (Execution, Idempotency & Reconciliation)

| Mã | Hạng mục kiểm tra | Mức độ | Trạng thái | Bằng chứng xác minh |
| :--- | :--- | :---: | :---: | :--- |
| D1 | Mọi lệnh gắn `client_order_id` lũy đẳng (retry khi timeout không tạo lệnh trùng) | `HARD BLOCKER` | `[ ] PASS / FAIL` | `<Timeout drill>` |
| D2 | Làm tròn chuẩn `tick_size`, `lot_size`, `min_notional` và xử lý đúng Partial Fill / Reject | `HARD BLOCKER` | `[ ] PASS / FAIL` | `<Test log>` |
| D3 | Đối soát định kỳ & khi khởi động lại lấy trạng thái sàn/broker làm *Source of Truth* | `HARD BLOCKER` | `[ ] PASS / FAIL` | `<Restart drill>` |
| D4 | Tự động phát hiện và báo động vị thế trôi (*position mismatch* / lệnh treo *orphan order*) | `REQUIRED` | `[ ] PASS / FAIL` | `<Alert test>` |

## E. Bảo Mật, Hạ Tầng & Giám Sát (Security, Infra & Telemetry)

| Mã | Hạng mục kiểm tra | Mức độ | Trạng thái | Bằng chứng xác minh |
| :--- | :--- | :---: | :---: | :--- |
| E1 | API Key đặc quyền tối thiểu (tắt Withdraw/Transfer), lưu qua secret/env, 0 rò rỉ trong log/git | `HARD BLOCKER` | `[ ] PASS / FAIL` | `<Security check>` |
| E2 | Ghi đầy đủ Audit Log có dấu thời gian UTC: input snapshot, decision, arrival price, fill price | `HARD BLOCKER` | `[ ] PASS / FAIL` | `<Sample log>` |
| E3 | Cảnh báo tức thời hoạt động (khi lỗi API, kill-switch, drift vượt ngưỡng, tiến trình chết) | `REQUIRED` | `[ ] PASS / FAIL` | `<Test alert>` |
| E4 | Chạy đồng thời Shadow/Paper Runner để phục vụ phân rã Live–Paper–Backtest Drift | `REQUIRED` | `[ ] PASS / FAIL` | `<Runner status>` |

## F. Vận Hành Đặc Thù Lớp Tài Sản & Kế Hoạch Tăng Vốn (Asset-Class Ops & Ramp-Up)

| Mã | Hạng mục kiểm tra | Mức độ | Trạng thái | Bằng chứng xác minh |
| :--- | :--- | :---: | :---: | :--- |
| F1 | **Crypto 24/7**: IP whitelist, giám sát liquidation/margin, funding spike, trực cảnh báo 24/7 | `REQUIRED` / `N/A` | `[ ] PASS / N/A` | `<Runbook>` |
| F2 | **Equities/ETF**: Kiểm soát halts/LULD, corporate action refresh trước phiên, short locate/borrow | `REQUIRED` / `N/A` | `[ ] PASS / N/A` | `<Runbook>` |
| F3 | **Futures/FX**: Lịch roll trước First Notice Day, biên ký quỹ duy trì, giới hạn gap cuối tuần | `REQUIRED` / `N/A` | `[ ] PASS / N/A` | `<Runbook>` |
| F4 | Đã chốt lộ trình **Canary Capital Ramp-Up** (5–10% → 25% → 50% → 100%) & ngưỡng dừng khẩn | `HARD BLOCKER` | `[ ] PASS / FAIL` | `<Ramp-up plan>` |

---

## Phán Quyết & Ký Duyệt (Sign-Off)
- **Kết quả tổng hợp**: `[ ] GO — CANARY LIVE` | `[ ] CONDITIONAL — EXTEND PAPER` | `[ ] NO-GO`
- **Vốn cấp ban đầu & Giới hạn Daily Loss / Hard DD**: `<Số vốn / % NAV>` | `<Daily Loss %>` | `<Hard DD %>`
- **Lịch rà soát Drift lần đầu (UTC)**: `<YYYY-MM-DD>`
- **Ghi chú điều kiện kèm theo / Rủi ro chấp nhận**: `<Ghi ngắn gọn>`
