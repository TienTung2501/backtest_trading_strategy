# Reference: Ngưỡng Chỉ Số Tearsheet & Bệnh Lý Đường Cong Vốn

Tài liệu tham chiếu định lượng đi kèm Skill `tearsheet-diagnostic-review`. Các ngưỡng dưới đây tính trên lợi nhuận **ròng (Net of all costs)**, đã chuẩn hóa năm đúng lớp tài sản và áp dụng cho giai đoạn **Out-of-Sample / Live** (lưu ý: kết quả In-Sample thường bị thổi phồng).

---

## 1. Ngưỡng Tham Khảo Theo Phong Cách Chiến Lược (OOS Net)

| Chỉ số | Trend-Following / CTA | Mean-Reversion / Stat-Arb | Carry / Risk Premia / Factor | Ghi chú diễn giải |
| :--- | :---: | :---: | :---: | :--- |
| **Sharpe Ratio (OOS Net)** | `0.6 – 1.2` (đơn mã: `0.4 – 0.8`) | `1.0 – 2.0` | `0.6 – 1.2` | Cao hơn nhiều cần kiểm toán pháp y trước |
| **Calmar / MAR Ratio** | `0.4 – 1.0+` | `0.6 – 1.5+` | `0.4 – 0.9` | Cần chuỗi tối thiểu $\ge 3$ năm |
| **Hit Rate (Win Rate)** | `35% – 48%` | `55% – 72%` | `50% – 65%` | Không bao giờ đọc độc lập với Payoff |
| **Payoff Ratio (AvgW / \|AvgL\|)** | `1.8 – 3.5+` | `0.6 – 1.2` | `0.8 – 1.5` | Tích `HitRate` và `Payoff` quyết định edge |
| **Profit Factor (Net)** | `1.25 – 2.0` | `1.30 – 2.2` | `1.20 – 1.8` | $< 1.15$ biên an toàn quá mỏng |
| **Return Skewness** | **Dương (`> +0.2`)** | Thường **âm (`< -0.3`)** | Thường **âm nhẹ đến âm sâu** | Negative skew đòi hỏi kiểm tra đuôi rất chặt |
| **Tail Ratio (P95 / \|P05\|)** | `> 1.10` | `0.80 – 1.05` | `0.75 – 1.00` | $< 0.80$ cảnh báo rủi ro đuôi trái nặng |
| **Cost-to-Gross-Profit** | `< 20% – 30%` | `< 25% – 35%` | `< 15% – 25%` | $> 40\%$ rất dễ sụp đổ khi trượt giá tăng |

---

## 2. Điều Chỉnh Kỳ Vọng Theo Lớp Tài Sản

| Đặc trưng | Crypto 24/7 | Equities / ETF | Futures / FX |
| :--- | :--- | :--- | :--- |
| **Annualization chuẩn** | `365` ngày/năm | `252` ngày/năm | `252 – 260` ngày/năm |
| **Biến động nền tài sản** | Rất cao (`50% – 100%+`/năm) | Trung bình (`15% – 30%`/năm) | Đa dạng (`6%` FX/Rates đến `35%+` Hàng hóa) |
| **MaxDD thực tế (Vol-targeted 15%)** | `20% – 35%` (đuôi dày 24/7) | `15% – 25%` | `15% – 25%` |
| **Yếu tố ăn mòn ẩn cần soi** | Funding rate đảo chiều, trượt giá altcoin mỏng, sự kiện sàn | Short borrow fee, thuế cổ tức, gap tin tức qua đêm | Chi phí roll hợp đồng, carry/swap, gap mở tuần |
| **Benchmark bắt buộc** | BTC/ETH Buy & Hold hoặc Crypto Cap-Weight + Cash | Chỉ số thị trường (S&P 500 / ngành) + Cash | Risk-free + CTA/Equal-Weight rổ tương đương |

---

## 3. Bảng 8 Bệnh Lý Đường Cong Vốn & Tearsheet Kinh Điển

| # | Tên Bệnh Lý | Triệu chứng trên Tearsheet | Cơ chế ẩn sau | Kiểm tra xác nhận | Lớp xử lý đúng |
| :-: | :--- | :--- | :--- | :--- | :--- |
| 1 | **Smooth-Line Negative Skew** | Đường cong thẳng mượt, Win Rate $> 75\%$, Sharpe rất cao nhưng Skew âm sâu | Bán bảo hiểm đuôi / bình quân giá xuống (*picking up pennies in front of a steamroller*) | Xem Kurtosis, Tail Ratio, Max Intraday/MTM DD và kịch bản stress crash | **Sizing & Risk** (hard stop, tail hedge, leverage cap) |
| 2 | **One-Hit Wonder** | Tổng CAGR đẹp nhưng 1 năm hoặc Top 5% lệnh chiếm $> 70\%$ tổng PnL | Ăn may một cú siêu chu kỳ (ví dụ 1 sóng Crypto hoặc 1 cú sốc vĩ mô) | Bỏ Top 5% trades / bỏ năm tốt nhất xem Sharpe còn dương không | **Signal / Alpha** (kiểm định lại tính lặp lại) |
| 3 | **Disguised Beta** | Lợi nhuận cao trong bull market, sập sâu cùng thị trường khi bear market | Thực chất là nắm giữ Long-only tài sản cơ sở có đòn bẩy, không có alpha thật | Hồi quy $r_{\text{strat}} = \alpha + \beta r_{\text{mkt}} + \varepsilon$; tách PnL Long vs Short | **Signal & Portfolio** (trung hòa beta hoặc kiểm định riêng Short/Cash) |
| 4 | **Cost Bleed (Chảy máu chi phí)** | Gross Sharpe $> 1.5$ nhưng Net Sharpe $< 0.5$, Cost/Gross $> 40\%$ | Turnover quá cao so với biên lợi nhuận mỗi lệnh (edge/trade quá nhỏ) | Tính edge ròng bps/trade vs tổng phí+slippage bps/trade; thử phí `1.5x/2x` | **Execution & Sizing** (rebalance buffer/inertia, hạ tần suất) |
| 5 | **Alpha Decay (Xói mòn cạnh tranh)** | 5 năm đầu xuất sắc, 2–3 năm gần nhất đi ngang hoặc giảm dần | Thị trường đông đúc hơn, cấu trúc vi mô đổi hoặc chiến lược đã quá phổ biến | Vẽ Rolling 12M/24M Sharpe & Rolling Expectancy theo thời gian | **Signal / Alpha** (tái thiết kế hoặc ngừng vận hành) |
| 6 | **Endless Underwater** | MaxDD không quá sâu nhưng thời gian chưa vượt đỉnh kéo dài $> 2 - 3$ năm | Chiến lược ngủ đông hoặc mất đồng bộ với chế độ biến động mới | Phân rã hiệu suất theo chế độ thị trường (Trending/Choppy, High/Low Vol) | **Portfolio & Signal** (ghép chiến lược bổ trợ đa chế độ) |
| 7 | **Vol-Regime Fragility** | Lãi ổn định lúc thị trường êm nhưng lỗ thảm khốc khi vol bật gấp 2–3 lần | Định cỡ cố định danh nghĩa (fixed notional) hoặc thiếu `vol_floor` | So sánh PnL phân vị High-Vol vs Low-Vol; kiểm tra lịch sử đòn bẩy | **Sizing & Risk** (Causal Vol Targeting + hard cap) |
| 8 | **Single-Asset Concentration** | Báo cáo ghi "danh mục 10 mã" nhưng 1–2 mã quyết định $> 60\%$ PnL và DD | Phân bổ không chuẩn hóa rủi ro hoặc các mã có tương quan hệ thống rất cao | Phân rã PnL/Risk Contribution từng mã và tính Effective Number of Bets | **Portfolio Allocation** (Risk Parity / HRP / giới hạn nhóm) |

---

## 4. Các Ngộ Nhận Chết Người Khi Đọc Tearsheet
1. **Nhìn Win Rate quên Expectancy**: Win Rate `80%` vẫn cháy tài khoản nếu `Avg Loss = 5 × Avg Win`. Luôn kiểm tra kỳ vọng ròng: $\text{Expectancy}_{\text{net}} = p \cdot \text{AvgWin}_{\text{gross}} - (1 - p) \cdot |\text{AvgLoss}_{\text{gross}}| - \text{AvgCost}$ (hoặc dùng trực tiếp $\text{AvgWin}_{\text{net}}$, $\text{AvgLoss}_{\text{net}}$ mà không trừ `AvgCost` thêm lần thứ hai).
2. **Dùng Sharpe chuẩn cho phân phối đuôi dày**: Với chiến lược có Skew âm và Kurtosis cao, Sharpe truyền thống phóng đại mức độ an toàn thực tế — bắt buộc xem kèm **Sortino, Calmar, Tail Ratio và PSR/DSR**.
3. **So sánh tuyệt đối không chuẩn hóa rủi ro**: Một chiến lược có *arithmetic excess return* `40%`/năm ở Vol `60%` (Sharpe $\approx 0.67$ với $r_f = 0$; CAGR thực tế còn thấp hơn nhiều do variance drag $\approx \frac{1}{2}\sigma^2 \approx 18\%$) không "tốt hơn" chiến lược có *arithmetic excess return* `15%`/năm ở Vol `12%` (Sharpe $\approx 1.25$, variance drag chỉ $\approx 0.7\%$) — cần so sánh ở cùng mức biến động mục tiêu và không đồng nhất $\text{CAGR}/\sigma$ với Sharpe khi Vol cao.
