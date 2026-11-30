---
name: backtest-forensic-audit
description: "Kiểm toán pháp y kết quả backtest và mã nguồn chiến lược nhằm phát hiện look-ahead bias, data leakage, ảo giác khớp lệnh, sai lệch chi phí, lỗi sổ cái và cờ đỏ thống kê (backtest forensic audit, look-ahead detection, truncation test, gross vs net, cost 2x, intrabar fill, accounting conservation, red flags). Kích hoạt ngay sau khi có kết quả backtest đầu tiên, trước khi chạy kiểm định độ bền vững, hoặc bất cứ khi nào kết quả backtest trông quá đẹp một cách bất thường."
---

# Skill: Kiểm Toán Pháp Y Backtest (Backtest Forensic Audit)

Mọi kết quả backtest ấn tượng đều phải bị coi là **nghi vấn (guilty until proven innocent)** cho tới khi vượt qua kiểm toán pháp y về nhân quả dữ liệu, cơ chế khớp lệnh thực tế và bảo toàn sổ cái kế toán.

---

## Bước 0: Self-Discovery & Gap Check (Bắt Buộc Trước Khi Kiểm Toán)

Trước khi chạy bài kiểm thử, **MUST** khảo sát codebase hiện hành để nhận diện các điểm dễ phát sinh bias ngầm:

1. **Signal & Data Pipeline**: Xem cách tạo chỉ báo, resample khung thời gian lớn (HTF), chuẩn hóa/scaling, và nạp danh sách tài sản (có điểm dữ liệu tương lai hay survivorship bias không).
2. **Execution Simulator**: Kiểm tra giá khớp mặc định (`close[t]` vs `open[t+1]`), quy tắc khớp limit/stop, xử lý gap qua stop, và thứ tự xử lý khi cùng nến chạm cả SL lẫn TP.
3. **Cost & Holding Model**: Xác định những khoản chi phí nào **đã có** và **còn thiếu** so với lớp tài sản mục tiêu (commission, half-spread, slippage, market impact, funding rate, borrow fee, futures roll/FX swap).
4. **Portfolio Accounting & Metrics Engine**: Kiểm tra cách cập nhật equity theo từng bar (mark-to-market vs closed-only), hệ số annualization và xử lý `NaN`/bankruptcy/`tick_size`.

> **Nguyên tắc**: Mọi lỗ hổng của simulator (ví dụ: không có dữ liệu funding rate lịch sử hay thiếu intrabar tie-breaker) đều phải ghi nhận là **Audit Finding** và đánh giá mức độ ảnh hưởng định lượng.

---

## Quy Trình Kiểm Toán Pháp Y (5 Bước Bắt Buộc)

### Bước 1: Kiểm Toán Nhân Quả & Chống Rò Rỉ (Causality & Leakage Probes)
Thực hiện kiểm tra cả mã nguồn (*static review*) lẫn thực nghiệm (*behavioral probe*):
1. **Truncation / Prefix Invariance Test**:
   - Chạy bộ tạo feature/signal trên toàn bộ chuỗi `[0..T]` để lấy `S_full`.
   - Cắt chuỗi tại ít nhất 3 mốc ngẫu nhiên `k` và chạy lại trên `[0..k]` để lấy `S_prefix`.
   - **Điều kiện đạt**: `S_full[t] == S_prefix[t]` (sai số `≤ 1e-12`) với mọi `t ≤ k`. Bất kỳ sai lệch nào → **CRITICAL Look-Ahead Leakage**.
2. **Bar-to-Fill Alignment & HTF Causality**:
   - Xác minh mọi tín hiệu dùng `High`/`Low`/`Close`/`Volume` của bar `t` chỉ tạo lệnh khớp sớm nhất tại `open[t+1]`.
   - Xác minh dữ liệu HTF chỉ xuất hiện sau khi nến HTF đóng hoàn toàn (`t_htf_close <= t_ltf`).
3. **Preprocessing, ML & Universe Leakage**:
   - Xác minh scaler, z-score, PCA, feature selection và tối ưu tham số không fit trên toàn tập dữ liệu.
   - Xác minh không có *Survivorship Bias* (Equities thiếu mã hủy niêm yết, Crypto thiếu coin sụp đổ) và không dùng số liệu cơ bản/vĩ mô trước ngày công bố thực tế (*Point-in-Time*).

### Bước 2: Kiểm Toán Khớp Lệnh, Thanh Khoản & Chi Phí Thực Tế
1. **Gross vs Net Edge Decomposition**:
   - Tách rõ *Gross Return*, *Commission*, *Slippage/Spread*, và *Holding Costs* (funding/borrow/roll).
   - Tính **Breakeven Cost per Trade / per Turnover Unit** và đối chiếu với chi phí thực tế theo lớp tài sản.
2. **Cost `2x` Stress & Execution Delay (`+1 bar`)**:
   - Chạy lại với chi phí gấp đôi (`2x`) và trễ khớp lệnh thêm `1 bar` (hoặc giảm chất lượng giá khớp). Nếu alpha sụp đổ ngay lập tức → nghi vấn cao là *microstructure artifact* hoặc *thin-edge illusion*.
3. **Order Fill & Gap Mechanics**:
   - **Limit order**: Cấm giả định khớp 100% khi giá thị trường chỉ chạm đúng mức limit (`Low == limit_buy` hoặc `High == limit_sell`); yêu cầu giá xuyên qua mức hoặc áp tỷ lệ fill bảo thủ.
   - **Stop / Gap-through**: Khi `Open` nhảy qua mức stop, lệnh phải khớp tại `Open` (kèm slippage), **không** khớp tại giá stop lý thuyết.
   - **Intrabar SL/TP collision**: Nếu cùng 1 nến chạm cả SL và TP mà không có sub-bar/tick data → bắt buộc xử lý theo **worst-case (SL khớp trước)**.
4. **Liquidity & Asset-Class Holding Costs**:
   - Kiểm tra tỷ lệ khối lượng lệnh so với thanh khoản bar/ADV (cảnh báo khi vượt mức tham gia thực tế gây market impact).
   - Xác minh đã tính đủ chi phí đặc thù: **Crypto Perp** (funding rate 8h/kỳ), **Equities Short** (borrow fee + locate), **Futures/FX** (roll cost / swap / carry).

### Bước 3: Kiểm Toán Sổ Cái & Toàn Vẹn Toán Tài Chính
1. **Đồng nhất thức bảo toàn sổ cái (Accounting Conservation Identity)**:
   - Kiểm tra tại mọi mốc kết thúc (và các mốc mẫu):
     $$\text{Equity}_T = \text{Equity}_0 + \text{Realized PnL} + \text{Unrealized PnL} - \sum \text{Costs}_{\text{all-in}}$$
   - Sai lệch vượt ngưỡng làm tròn số thực → **CRITICAL Accounting Bug**.
2. **Drawdown & Annualization Integrity**:
   - Xác minh Max Drawdown được tính từ đường cong **Mark-to-Market Equity** theo từng bar (bao gồm lỗ chưa thực hiện trong lệnh mở), không chỉ từ chuỗi closed trades.
   - Xác minh hệ số chuẩn hóa năm khớp lớp tài sản (**Crypto 365**, **Equities 252**, **Futures/FX 252–260**) và đúng tần suất bar (không dùng nhầm `sqrt(252)` cho chuỗi bar 1h hoặc chuỗi Crypto 365 ngày).
3. **Edge Cases & Precision**:
   - Kiểm tra đường cong equity không có `NaN`/`Inf`, không chia cho 0, dừng đặt lệnh nếu chạm ngưỡng phá sản (`Equity ≤ 0` hoặc margin call), và khối lượng được làm tròn xuống (`floor`) theo `step_size`/`lot_size`.

### Bước 4: Quét Cờ Đỏ Định Lượng (Quantitative Red Flags Scan)
Đối chiếu toàn bộ chỉ số, phân phối lệnh và đồ thị equity với danh mục chuẩn tại [red_flags_checklist.md](./references/red_flags_checklist.md), tập trung vào:
- Sharpe/Calmar cao bất thường so với tần suất và lớp tài sản ("too good to be true").
- Tương quan bất thường giữa tín hiệu và return cùng kỳ `t` (dấu hiệu leak 1 bar).
- Độ tập trung PnL quá cao vào số ít giao dịch/sự kiện đơn lẻ hoặc 1 giai đoạn lịch sử.
- Tỷ lệ thắng & tỷ lệ lời/lỗ mâu thuẫn với bản chất chiến lược (ví dụ: Trend-Following nhưng win rate 75% kèm đường cong equity thẳng tắp).

### Bước 5: Lập Báo Cáo Pháp Y & Ra Phán Quyết (Forensic Verdict)
- Phân loại rõ từng phát hiện theo mức độ `CRITICAL` / `MAJOR` / `MINOR`, kèm bằng chứng cụ thể (đoạn logic, mốc thời gian, chênh lệch định lượng).
- Ra đúng 1 trong 3 phán quyết cuối:
  - **`CLEAN`**: 0 lỗi `CRITICAL`, mọi lỗi `MAJOR` đã có bằng chứng kiểm chứng an toàn → đủ điều kiện chuyển sang `robustness-and-validation`.
  - **`SUSPECT — REMEDIATE`**: Chưa thấy look-ahead trực tiếp nhưng thiếu kiểm chứng quan trọng (thiếu holding cost, chưa chạy truncation test, thiếu dữ liệu delisted...) → phải bổ sung/sửa trước khi kết luận.
  - **`INVALID — REJECT`**: Phát hiện bất kỳ lỗi `CRITICAL` nào (look-ahead/leakage, fill phi thực tế, sai bảo toàn sổ cái, hoặc alpha chết ở chi phí thực tế) → bác bỏ toàn bộ kết quả backtest hiện tại.

---

## Đầu Ra Bắt Buộc (Forensic Audit Report)

1. **Verdict**: `CLEAN` | `SUSPECT — REMEDIATE` | `INVALID — REJECT`.
2. **Self-Discovery Gap Summary**: Những hạn chế cố hữu của engine/dữ liệu trong repo hiện hành.
3. **Probe Results Table**: Kết quả của Truncation Test, Gross-vs-Net, Cost `2x`, Delay `+1 bar`, Accounting Conservation, và MTM Drawdown check.
4. **Findings List**: Danh sách lỗi theo mức `CRITICAL / MAJOR / MINOR` kèm hành động khắc phục cụ thể.
