# Reference: Công Thức Position Sizing & Ngưỡng Risk Engine Đa Lớp Tài Sản

Tài liệu tham chiếu định lượng đi kèm Skill `position-sizing-and-risk-engine`. Mọi công thức dưới đây đều **nhân quả (causal)** — chỉ sử dụng dữ liệu quan sát tính đến thời điểm đóng nến $t$.

---

## 1. Ước Lượng Biến Động Nhân Quả (Causal Volatility Estimators)

### 1.1 Chuẩn hóa năm theo lớp tài sản
$$\sigma_{\text{ann}, t} = \sigma_{\text{bar}, t} \times \sqrt{N_{\text{bars/year}}}$$
- **Crypto 24/7**: $N_{\text{day}} = 365$ (khung 1h: $8760$; 4h: $2190$).
- **Equities / ETF**: $N_{\text{day}} = 252$ (khung intraday tính theo số thanh thực trong phiên giao dịch chuẩn).
- **Futures / FX**: $N_{\text{day}} = 252 - 260$ (theo lịch giao dịch thực tế của sàn/hợp đồng).

### 1.2 EWMA Blended Volatility & Volatility Floor
Dùng phối trộn biến động ngắn hạn và dài hạn để phản ứng nhanh khi sốc biến động nhưng không phình vị thế quá đà trong giai đoạn nén biến động kéo dài:
$$\sigma^2_{\text{ewma}, t} = \lambda \sigma^2_{\text{ewma}, t-1} + (1 - \lambda) r_t^2 \quad (\text{ví dụ } \lambda_{\text{fast}} \approx 0.94 \text{ tương đương span } \sim 32\text{d})$$
$$\sigma_{\text{blend}, t} = w_{\text{fast}} \cdot \sigma_{\text{fast}, t} + (1 - w_{\text{fast}}) \cdot \sigma_{\text{slow}, t} \quad (\text{thường } w_{\text{fast}} \in [0.6, 0.7],\; \sigma_{\text{slow}} \text{ dài } 1\text{–}3\text{ năm})$$
$$\sigma_{\text{eff}, t} = \max\left(\sigma_{\text{blend}, t},\; \sigma_{\text{floor}}\right)$$
- **Vai trò của $\sigma_{\text{floor}}$**: Chặn mẫu số tiến sát $0$ trước các cú sốc thanh khoản/tin tức (ví dụ $\sigma_{\text{floor}} \ge 10\text{–}15\%$/năm với Crypto, $\ge 5\text{–}8\%$/năm với Equities/ETF, $\ge 3\text{–}5\%$/năm với FX/Rates).

---

## 2. Các Mô Hình Position Sizing Chuẩn Ngành

### 2.1 Volatility Targeting (Chuẩn CTA / Systematic)
Với dự báo đã chuẩn hóa $f_t \in [-f_{\max}, +f_{\max}]$ có độ lớn kỳ vọng $\mathbb{E}[|f_t|] = f_{\text{avg}}$ (ví dụ thang $[-20, +20]$ với $f_{\text{avg}} = 10$, hoặc thang $[-1, +1]$ với $f_{\text{avg}} = 0.5$):
$$\text{Notional}_{\text{target}, t} = \text{Equity}_t \times \frac{\sigma_{\text{target}}}{\sigma_{\text{eff, ann}, t}} \times \frac{f_t}{f_{\text{avg}}}$$
Quy đổi sang số lượng hợp đồng / đơn vị tài sản:
$$Q_{\text{target}, t} = \frac{\text{Notional}_{\text{target}, t}}{P_t \times M_{\text{contract}} \times \text{FX}_{\text{quote}\to\text{base}, t}}$$
Trong đó $M_{\text{contract}}$ là hệ số nhân hợp đồng (`1` cho spot/cổ phiếu), sau đó làm tròn bảo thủ về bội số `lot_step` hướng về $0$.

### 2.2 ATR / Risk-per-Trade Sizing & Chandelier Stop
Phù hợp cho chiến lược có điểm dừng lỗ cấu trúc rõ ràng:
$$\text{StopDistance}_t = k \cdot \text{ATR}_{N, t} \quad (k \text{ thường } 2.0\text{–}4.0 \text{ tùy nhiễu thị trường})$$
$$Q_{\text{target}, t} = \frac{\text{Equity}_t \times r_{\text{trade}}}{\text{StopDistance}_t \times M_{\text{contract}} \times \text{FX}_{\text{quote}\to\text{base}, t}}$$
- **Chandelier Trailing Stop**:
  - Vị thế Long: $\text{Stop}_t = \max(\text{Stop}_{t-1},\; \text{HighestHigh}_{L, t} - k \cdot \text{ATR}_{N, t})$
  - Vị thế Short: $\text{Stop}_t = \min(\text{Stop}_{t-1},\; \text{LowestLow}_{L, t} + k \cdot \text{ATR}_{N, t})$
- Lưu ý: $r_{\text{trade}}$ thường nằm trong khoảng $0.25\% - 1.0\%$ NAV mỗi lệnh độc lập (và phải giảm thêm khi nhiều lệnh tương quan cùng mở).

### 2.3 Fractional Kelly (Cận Trên Tham Chiếu)
- Xấp xỉ liên tục: $f^*_{\text{full}} = \frac{\mu - r_f}{\sigma^2}$ (với lợi nhuận phân phối chuẩn).
- Giao dịch rời rạc: $f^*_{\text{full}} = p - \frac{1 - p}{b}$ (với $p$: win rate, $b$: payoff ratio).
- **Thực chiến bắt buộc**: Chỉ dùng **Quarter-Kelly đến Half-Kelly** ($0.25 f^* \text{ đến } 0.50 f^*$) và luôn kẹp dưới trần đòn bẩy cứng, vì sai lệch ước lượng $\mu$ khiến Full Kelly dẫn tới biến động vốn cực đoan và drawdown $> 50\%$.

### 2.4 Position Inertia / Rebalance Buffer (Giảm Turnover)
Để tránh đảo vị thế liên tục do nhiễu nhỏ từ biến động hoặc dự báo:
$$\Delta Q_t = |Q_{\text{target}, t} - Q_{\text{current}, t}|$$
Chỉ gửi lệnh điều chỉnh khi $\Delta Q_t > \delta \cdot Q_{\text{avg}, t}$ (với $\delta \approx 0.10$, hoặc tính theo mức chi phí giao dịch biên nhỏ hơn lợi ích điều chỉnh rủi ro). Ngoại lệ: các lệnh cắt giảm rủi ro khẩn cấp từ Risk Engine **luôn bỏ qua buffer** và thực thi ngay.

---

## 3. Bảng Ngưỡng Tham Khảo Risk Controls 3 Tầng Theo Lớp Tài Sản

| Tham số kiểm soát rủi ro | Crypto 24/7 | Equities / ETF | Futures / FX |
| :--- | :---: | :---: | :---: |
| **Target Vol danh mục ($\sigma_{\text{target}}$)** | $15\% - 25\%$ (bảo thủ) | $10\% - 15\%$ | $10\% - 20\%$ |
| **Gross Leverage Cap (Hard)** | $1.0\times - 2.0\times$ (spot/low-lev perp) | $1.0\times - 2.0\times$ (Reg-T) | $2.0\times - 5.0\times$ (tùy asset vol) |
| **Max Single-Asset Risk / Weight** | $\le 15\% - 25\%$ NAV (altcoin thấp hơn) | $\le 5\% - 15\%$ NAV | $\le 15\% - 25\%$ risk budget |
| **Liquidity Cap (% ADV)** | $\le 1\% - 2\%$ 24h real volume | $\le 1\% - 3\%$ 20d ADV | $\le 1\% - 2\%$ front-month ADV |
| **Margin Utilization Cap** | $\le 30\% - 40\%$ (tránh thanh lý 24/7) | $\le 50\% - 65\%$ | $\le 40\% - 50\%$ initial margin |
| **DD Soft De-risking (Tầng 2)** | Bắt đầu giảm quy mô ở $-10\% \text{ đến } -15\%$ | Bắt đầu ở $-8\% \text{ đến } -10\%$ | Bắt đầu ở $-8\% \text{ đến } -12\%$ |
| **Hard Circuit Breaker (Tầng 3)** | Daily $-5\%$, MaxDD $-20\% \text{ đến } -25\%$ | Daily $-3\%$, MaxDD $-15\% \text{ đến } -20\%$ | Daily $-3\% \text{ đến } -4\%$, MaxDD $-15\% \text{ đến } -20\%$ |

*(Các ngưỡng trên là điểm khởi đầu chuẩn quỹ — phải hiệu chỉnh theo khẩu vị rủi ro, đòn bẩy thực tế và kết quả stress test của từng danh mục.)*

---

## 4. Các Bẫy Position Sizing Kinh Điển Cần Tránh
1. **Volatility Compression Trap**: Không có `vol_floor` nên khi thị trường đi ngang siêu hẹp, Vol Targeting tăng đòn bẩy lên $3\times-5\times$ ngay trước cú phá vỡ sốc.
2. **Stop-Loss Whip-Saw trên Trend-Following**: Đặt stop quá gần ($< 1.5\text{ ATR}$) làm cắt cụt các lệnh thắng lớn nhất và biến kỳ vọng dương thành âm sau phí.
3. **Cliff De-Risking (Cắt đúng đáy)**: Tắt chiến lược về `0%` ngay tại đáy MaxDD rồi không có quy tắc vào lại khiến tài khoản bị "khóa lỗ" vĩnh viễn.
4. **Compounding Bias khi đánh giá Alpha**: Dùng lãi kép vốn toàn kỳ che giấu giai đoạn đầu yếu kém hoặc khiến 1 giai đoạn biến động cuối kỳ thống trị toàn bộ PnL.
