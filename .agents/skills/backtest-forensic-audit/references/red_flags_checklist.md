# Backtest Forensic Audit — Red Flags Checklist

> Tài liệu tham chiếu cho `backtest-forensic-audit`. Phân loại cờ đỏ theo mức độ nghiêm trọng:
> - **`CRITICAL` (Auto-Reject)**: Bắt buộc bác bỏ kết quả backtest hiện tại cho tới khi sửa gốc rễ và chạy lại.
> - **`MAJOR` (Must Investigate)**: Không được kết luận `CLEAN` nếu chưa có bằng chứng kiểm chứng giải thích thỏa đáng.
> - **`MINOR` (Monitor / Document)**: Ghi nhận vào rủi ro mô hình và theo dõi ở giai đoạn validation/paper.

---

## 1. Cờ Đỏ Nhân Quả & Rò Rỉ Dữ Liệu (Look-Ahead & Leakage)

| Mức độ | Cờ đỏ (Red Flag) | Bài kiểm thử chẩn đoán (Diagnostic Probe) | Khắc phục chuẩn ngành |
| :---: | :--- | :--- | :--- |
| `CRITICAL` | **Truncation Test thất bại** (`S_prefix[t] != S_full[t]`) | So sánh tín hiệu chạy trên `[0..k]` với `[0..T]` tại ≥ 3 mốc `k` | Loại bỏ mọi phép toán toàn chuỗi (`shift(-n)`, centered window, full-sample normalization/PCA) |
| `CRITICAL` | **Khớp lệnh ở `close[t]` dùng tín hiệu `close[t]`** | Kiểm tra timestamp tạo tín hiệu vs timestamp khớp lệnh; test trễ `+1 bar` | Ép độ trễ khớp lệnh sang `open[t+1]` (hoặc VWAP sau `t`) |
| `CRITICAL` | **HTF Look-Ahead** (dùng nến tuần/ngày chưa đóng cho bar 1h/4h) | Kiểm tra timestamp `t_htf_close <= t_ltf` trước khi forward-fill | Dịch HTF theo thời điểm **đóng nến hoàn tất** rồi mới `asof` / `ffill` |
| `CRITICAL` | **Sharpe giảm > 50% khi dịch trễ `+1 bar`** (ở chiến lược giữ lệnh nhiều ngày) | So sánh Sharpe ở độ trễ khớp lệnh `0 bar` vs `+1 bar` | Rà soát leak 1 bar ở giá khớp, công thức return hoặc tín hiệu |
| `CRITICAL` | **Survivorship Bias** (Equities thiếu mã delisted / Crypto thiếu coin sập) | Kiểm tra số mã từng tồn tại trong quá khứ vs danh sách hiện tại | Dùng point-in-time constituents hoặc thêm sensitivity penalty cho delisting |
| `MAJOR` | **Feature/Scaler fit toàn tập** trước khi chia IS/OOS | Kiểm tra vòng lặp fit scaler, quantile binning, label generation | Fit mọi biến đổi strictly bên trong từng train fold (causal rolling hoặc fit-on-train) |
| `MAJOR` | **Publication Lag bị bỏ qua** (BCTC, CPI, on-chain revised data) | Đối chiếu ngày phát hành thực tế (*as-reported date*) với ngày áp dụng | Áp dụng lag công bố bảo thủ theo nguồn dữ liệu Point-in-Time |

---

## 2. Cờ Đỏ Khớp Lệnh, Thanh Khoản & Chi Phí (Execution & Costs)

| Mức độ | Cờ đỏ (Red Flag) | Bài kiểm thử chẩn đoán | Khắc phục chuẩn ngành |
| :---: | :--- | :--- | :--- |
| `CRITICAL` | **Chi phí = 0 hoặc chỉ tính commission** (bỏ spread/slippage) | Kiểm tra bảng phân rã Gross vs Net và chi phí trung bình mỗi lượt vào/ra | Bổ sung đủ all-in cost (commission + half-spread + slippage + impact) |
| `CRITICAL` | **Chiến lược lỗ ròng ở Cost `2x`** (Net Sharpe ≤ 0) | Chạy Stress Test chi phí `2x` | Giảm turnover, tăng holding horizon, cải thiện cấu trúc thực thi hoặc loại bỏ |
| `CRITICAL` | **Limit order fill 100% tại đúng cực trị `High`/`Low`** | Kiểm tra tỷ lệ fill khi `limit_price == bar.low` hoặc `bar.high` | Chỉ cho fill khi giá **xuyên qua** mức limit hoặc áp fill-probability < 100% |
| `CRITICAL` | **Stop-loss fill tại giá stop khi thị trường mở cửa gap vượt qua** | Lọc các lệnh SL ở các phiên gap lớn (Equities overnight, Crypto flash crash) | Ép khớp tại `open` (kèm slippage bất lợi) khi gap vượt mức stop |
| `CRITICAL` | **Intrabar SL/TP xử lý theo best-case (TP trước SL)** | Kiểm tra các nến đồng thời chạm cả SL và TP | Mặc định **worst-case (SL trước TP)** khi không có sub-bar/tick data |
| `MAJOR` | **Thiếu Holding Costs theo lớp tài sản** | Kiểm tra tổng chi phí funding (Crypto Perp), borrow fee (Equity short), roll/swap (Futures/FX) | Bổ sung lịch sử funding/borrow/roll thực tế hoặc trừ biên chi phí bảo thủ |
| `MAJOR` | **Vượt ngưỡng thanh khoản (Capacity Illusion)** | Đo `order_notional / bar_dollar_volume` và `position_size / ADV` | Giới hạn participation rate (ví dụ ≤ 1%–5% bar volume / ≤ 1%–2% ADV) và thêm square-root impact |
| `MINOR` | **Breakeven cost < 1.5x chi phí ước tính hiện tại** | Tính `Gross PnL / Total Traded Notional` so với chi phí all-in | Biên an toàn mỏng — bắt buộc kiểm định chặt chi phí thực thi trên Paper/Live |

---

## 3. Cờ Đỏ Sổ Cái & Toán Tài Chính (Accounting & Numerical)

| Mức độ | Cờ đỏ (Red Flag) | Bài kiểm thử chẩn đoán | Khắc phục chuẩn ngành |
| :---: | :--- | :--- | :--- |
| `CRITICAL` | **Vỡ đồng nhất thức bảo toàn sổ cái** | Đối soát `Final Eq` vs `Init Eq + Realized + Unrealized - All Costs` | Truy vết từng giao dịch, sửa lỗi double-count phí, sai multiplier hoặc sai ký hiệu cashflow |
| `CRITICAL` | **Max Drawdown tính từ closed trades** (bỏ qua lỗ MTM đang mở) | So sánh MaxDD theo bar-by-bar equity curve vs trade-by-trade equity | Tính lại toàn bộ chuỗi equity & drawdown theo **Mark-to-Market từng bar** |
| `CRITICAL` | **Sai hệ số Annualization** (nhầm tần suất hoặc lớp tài sản) | Kiểm tra `sqrt(N)` dùng trong Sharpe/Vol so với khung thời gian & loại tài sản | Chuẩn hóa: **Crypto 365**, **Equities 252**, **Futures/FX 252–260** nhân đúng số bar/ngày |
| `CRITICAL` | **Giao dịch tiếp sau khi phá sản (`Equity ≤ 0`)** | Kiểm tra `min(equity_curve)` và trạng thái vị thế sau điểm âm tiền | Bắt buộc kích hoạt liquidation/halt khi chạm ngưỡng phá sản hoặc maintenance margin |
| `MAJOR` | **Lợi nhuận cộng dồn sai dạng** (cộng tuyến tính simple returns hoặc ghép sai log returns) | Đối chiếu CAGR từ `Equity_T / Equity_0` với chuỗi return từng kỳ | Dùng tích lũy nhân `(1 + r_t)` cho simple returns; chuẩn hóa rõ simple vs log |
| `MINOR` | **Không làm tròn `tick_size` / `step_size` (`floor`)** | So sánh khối lượng lệnh fractional với chuẩn sàn/broker (đặc biệt Futures/Equities lot) | Áp dụng làm tròn xuống (`floor`) cho quantity và làm tròn đúng tick cho price |

---

## 4. Cờ Đỏ Hiệu Suất "Quá Đẹp Để Là Thật" (Too Good To Be True — Theo Lớp Tài Sản)

> Các ngưỡng dưới đây không tự động chứng minh gian lận, nhưng nếu vượt ngưỡng ở khung thời gian **Daily / Multi-day (Low–Mid Frequency)** thì xác suất có bug/look-ahead/overfitting cực cao → **MUST audit kỹ trước khi tin**.

| Chỉ số / Hiện tượng | Equities / ETF (Daily+) | Futures / FX (Daily+) | Crypto 24/7 (Daily+) | Phân loại & Hành động |
| :--- | :---: | :---: | :---: | :--- |
| **Net Sharpe Ratio (đa năm OOS)** | `> 2.0` | `> 2.0` | `> 2.5` | `MAJOR` — Kiểm tra ngay look-ahead, chi phí, annualization & data snooping |
| **Sharpe > 3.5 (không phải HFT/Market-Making)** | `> 3.0` | `> 3.0` | `> 3.5` | `CRITICAL` (nghi vấn cao) — Bắt buộc chứng minh bằng Truncation Test & trace từng lệnh |
| **Đường cong equity gần như đường thẳng (`R² > 0.98`, MaxDD < 3%)** | Bất thường | Bất thường | Bất thường | `MAJOR` — Rà soát leak, bug mark-to-market hoặc bỏ qua vị thế mở đang âm |
| **Trend-Following nhưng Win Rate > 65%** | Bất thường | Bất thường | Bất thường | `MAJOR` — Kiểm tra lại logic chốt lời/cắt lỗ (có thể đang gồng lỗ hoặc leak) |
| **Mean-Reversion nhưng Avg Win >> Avg Loss & Win Rate > 70%** | Bất thường | Bất thường | Bất thường | `MAJOR` — Rà soát limit fill ảo giác hoặc look-ahead vào cực trị trong nến |
| **Top-1% hoặc Top-5% lệnh đóng góp > 60%–80% tổng PnL** | Cảnh báo | Cảnh báo | Cảnh báo | `MAJOR` — Kiểm tra xem là *single-event luck* hay đặc tính phân phối đuôi dài bền vững |
| **Hiệu suất chỉ dương trong 1 năm / 1 bull market duy nhất** | Cảnh báo | Cảnh báo | Cảnh báo | `MAJOR` — Cắt lát theo năm & chế độ thị trường trước khi kết luận |
| **Số lượng giao dịch quá nhỏ (`< 30` trades tổng hoặc `< 10` sự kiện độc lập)** | Không đủ tin cậy | Không đủ tin cậy | Không đủ tin cậy | `MAJOR` — Không thể kết luận thống kê; cần mở rộng vũ trụ hoặc lịch sử |

---

## 5. Checklist Tóm Tắt Trước Khi Đóng Dấu `CLEAN`
- [ ] Truncation / Prefix Invariance Test đạt `100%` (sai số `≤ 1e-12`).
- [ ] Không khớp lệnh cùng nến tín hiệu; HTF causal; không survivorship/PIT leakage.
- [ ] Đủ all-in costs theo lớp tài sản (bao gồm funding/borrow/roll nếu áp dụng) và sống sót ở Cost `2x`.
- [ ] Gap-through stop và intrabar worst-case SL/TP đã được thực thi nghiêm ngặt.
- [ ] Accounting Conservation Identity cân khớp và MaxDD tính theo Mark-to-Market từng bar.
- [ ] Không còn cờ đỏ `CRITICAL`; mọi cờ đỏ `MAJOR` đã có lời giải thích định lượng và bằng chứng thực nghiệm.
