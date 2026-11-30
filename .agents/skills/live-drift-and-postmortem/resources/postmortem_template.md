# Mẫu Báo Cáo Hậu Kiểm Sự Cố Không Đổ Lỗi (Blameless Postmortem Template)

> **Nguyên tắc**: Hậu kiểm hướng vào hệ thống, dữ liệu, giả định mô hình và lớp kiểm soát — tuyệt đối không quy chụp cá nhân. Mọi sự cố Mức 2/3, lỗi Parity, sai lệch vị thế (*position mismatch*) hoặc tổn thất vượt mô hình rủi ro phải hoàn tất báo cáo này trước khi qua **Re-Entry Gate**.

## 1. Thông Tin Tổng Quan Sự Cố
- **Mã sự cố / Tiêu đề**: `<INC-YYYYMMDD-XX — Mô tả ngắn gọn>`
- **Mức độ nghiêm trọng**: `[ ] SEV-1 (Halt / Mất kiểm soát / Breach Hard Limit)` | `[ ] SEV-2 (De-Risk / Drift lớn / Parity Bug)` | `[ ] SEV-3 (Cảnh báo sớm / Near-Miss)`
- **Phạm vi ảnh hưởng**: `<Chiến lược, Lớp tài sản, Sàn/Broker, Tài khoản>`
- **Thời gian phát sinh → Phát hiện → Khoanh vùng → Khắc phục (UTC)**:
  - Bắt đầu: `<YYYY-MM-DD HH:MM:SS UTC>`
  - Phát hiện (MTTD): `<YYYY-MM-DD HH:MM:SS UTC>` (`<phút>`)
  - Khoanh vùng / An toàn (MTTM): `<YYYY-MM-DD HH:MM:SS UTC>` (`<phút>`)
  - Khắc phục triệt để: `<YYYY-MM-DD HH:MM:SS UTC>`
- **Người điều phối & Tham gia**: `<Vai trò / Tên>`

## 2. Tóm Tắt Tác Động Tài Chính & Rủi Ro (Quantified Impact)
| Chỉ số tác động | Giá trị thực tế | Kỳ vọng / Hạn mức | Chênh lệch |
| :--- | :---: | :---: | :---: |
| Tác động PnL ròng (USD & % NAV) | `<...>` | `<...>` | `<...>` |
| Implementation Shortfall / Trượt giá bất thường (bps) | `<...>` | `<...>` | `<...>` |
| Số lệnh lỗi / trùng / bỏ lỡ / sai khối lượng | `<...>` | `0` | `<...>` |
| Mức vượt giới hạn rủi ro (Exposure / Leverage / Daily Loss) | `<...>` | `<Hạn mức>` | `<...>` |
| Thời gian hệ thống ngừng / mất đồng bộ | `<phút>` | `0` | `<...>` |

## 3. Dòng Thời Gian Sự Cố (Timeline — Chuẩn UTC)
| Thời điểm (UTC) | Sự kiện / Tín hiệu / Log quan sát được | Hành động đã thực hiện |
| :--- | :--- | :--- |
| `<HH:MM:SS>` | `<Dữ liệu / Cảnh báo / Lệnh phát sinh>` | `<Phản ứng tự động hoặc thủ công>` |
| `<HH:MM:SS>` | `<...>` | `<...>` |

## 4. Phân Rã Nguyên Nhân & 5 Whys
- **Phân loại nguồn gốc chính** *(chọn tất cả mục liên quan)*:
  - `[ ] Parity / Logic Bug` | `[ ] Execution / Microstructure Drift` | `[ ] Market Data / Feed Anomaly`
  - `[ ] Pre-Trade Risk / Kill-Switch Gap` | `[ ] Infra / API / Connectivity` | `[ ] Model Assumption / Regime / Alpha Decay`
- **Đối chiếu 3 lớp (nếu là sự cố hiệu suất/khớp lệnh)**:
  - `Paper vs Backtest Replay (Parity Drift)`: `<Bằng chứng & mức lệch>`
  - `Live vs Paper (Execution / IS Drift)`: `<Delay / Spread-Impact / Missed-Fill / Fees-Carry (bps)>`
  - `Backtest Replay vs OOS Historical (Market/Model Drift)`: `<So sánh với regime cùng loại>`
- **Truy nguyên gốc rễ (5 Whys)**:
  1. *Tại sao sự cố xảy ra?* → `<...>`
  2. *Tại sao điều đó xảy ra?* → `<...>`
  3. *Tại sao lớp bảo vệ không chặn được?* → `<...>`
  4. *Tại sao giả định/quy trình lại cho phép lỗ hổng đó tồn tại?* → `<...>`
  5. *Nguyên nhân hệ thống cốt lõi (Root Cause)?* → `<...>`

## 5. Điểm Tốt & Khoảng Trống Kiểm Soát (What Worked vs Control Gaps)
- **Điểm hệ thống đã làm tốt** *(ví dụ: kill-switch chặn kịp tổn thất, cảnh báo nổ sau 30s, log đầy đủ để tái dựng)*:
  - `<...>`
- **Khoảng trống kiểm soát / phát hiện cần bịt kín**:
  - `<...>`

## 6. Kế Hoạch Hành Động Phòng Ngừa (CAPA — Corrective & Preventive Actions)
| ID | Loại hành động | Mô tả cụ thể | Chủ sở hữu | Hạn chót | Bắt buộc trước Re-Entry? | Trạng thái |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: |
| CAPA-1 | `Fix Code / Config` | `<Sửa nguyên nhân gốc>` | `<...>` | `<Date>` | `YES` | `OPEN` |
| CAPA-2 | `Regression Test` | `<Viết test tái dựng đúng sự cố>` | `<...>` | `<Date>` | `YES` | `OPEN` |
| CAPA-3 | `Risk / Alerting` | `<Bổ sung Pre-Trade Guard / Alert>` | `<...>` | `<Date>` | `YES` | `OPEN` |
| CAPA-4 | `Research Feedback` | `<Cập nhật chi phí/slippage/giả định vào Backtest>` | `<...>` | `<Date>` | `NO/YES` | `OPEN` |

## 7. Cổng Mở Lại Hệ Thống (Re-Entry Gate)
- `[ ]` Tất cả mục CAPA có cờ `Bắt buộc trước Re-Entry = YES` đã hoàn thành và qua kiểm thử.
- `[ ]` Đã chạy lại **Golden Parity Replay** và xác nhận đối soát vị thế/số dư khớp 100% với sàn/broker.
- `[ ]` Chế độ mở lại được chốt: `[ ] Canary Capital (<% vốn>)` | `[ ] Reduced Capital (<% vốn>)` | `[ ] Full Target` | `[ ] Retire Strategy`.
- **Phê duyệt mở lại (Ngày UTC / Người duyệt)**: `<YYYY-MM-DD>` / `<Tên / Vai trò>`
