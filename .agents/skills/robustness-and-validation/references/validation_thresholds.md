# Robustness & Validation — Thresholds, Formulas & Asset-Class Matrix

> Tài liệu tham chiếu cho `robustness-and-validation`. Mọi ngưỡng dưới đây áp dụng cho hiệu suất **ròng sau toàn bộ chi phí (Net of All-In Costs)** và đã vượt qua `backtest-forensic-audit` với trạng thái `CLEAN`.

---

## 1. Công Thức Chuẩn Quỹ (Institutional Reference Formulas)

### 1.1 Probabilistic Sharpe Ratio (PSR)
Ước lượng xác suất Sharpe thực $\text{SR}^* > \text{SR}_0$ khi chuỗi lợi nhuận không tuân theo phân phối chuẩn (có độ lệch $\hat{\gamma}_3$ và độ nhọn $\hat{\gamma}_4$, với phân phối chuẩn có $\gamma_3 = 0, \gamma_4 = 3$):

$$\text{PSR}(\text{SR}_0) = \Phi\!\left(\frac{(\widehat{\text{SR}} - \text{SR}_0)\sqrt{T - 1}}{\sqrt{1 - \hat{\gamma}_3\,\widehat{\text{SR}} + \frac{\hat{\gamma}_4 - 1}{4}\,\widehat{\text{SR}}^2}}\right)$$

- Trong đó $\widehat{\text{SR}}$ là Sharpe **không chuẩn hóa năm** (per-period) tương ứng với $T$ quan sát lợi nhuận cùng tần suất; $\Phi(\cdot)$ là hàm phân phối chuẩn tắc (CDF).
- Lưu ý: Khi chuỗi lợi nhuận có tự tương quan bậc 1 ($\hat{\rho}_1 > 0$), cần thay $T$ bằng cỡ mẫu hiệu dụng $T_{\text{eff}} \approx T \cdot \frac{1 - \hat{\rho}_1}{1 + \hat{\rho}_1}$ để tránh thổi phồng ý nghĩa thống kê.

### 1.2 Deflated Sharpe Ratio (DSR)
Là $\text{PSR}(\text{SR}_0^*)$ với ngưỡng kỳ vọng cực đại dưới giả thuyết rỗng khi đã chạy $N_{\text{trials}}$ thử nghiệm độc lập hiệu dụng (hoặc $N_{\text{eff}} \le N_{\text{trials}}$ khi các thử nghiệm tương quan với nhau):

$$\text{SR}_0^* \approx \sqrt{V[\{\widehat{\text{SR}}_n\}]}\left((1 - \gamma)\Phi^{-1}\!\left(1 - \frac{1}{N_{\text{eff}}}\right) + \gamma\,\Phi^{-1}\!\left(1 - \frac{1}{N_{\text{eff}}\,e}\right)\right) \quad (N_{\text{eff}} > 1)$$

- $\gamma \approx 0.57721566$ (hằng số Euler–Mascheroni); $V[\{\widehat{\text{SR}}_n\}]$ là phương sai Sharpe giữa các thử nghiệm đã chạy.
- Điều kiện biên: công thức áp dụng cho $N_{\text{eff}} > 1$; khi $N_{\text{eff}} = 1$ (duy nhất 1 thử nghiệm, không tối ưu tham số), quy ước $\text{SR}_0^* = 0$ (DSR quy về $\text{PSR}(0)$, tránh $\Phi^{-1}(0) = -\infty$).
- Diễn giải: `N_trials` càng lớn → ngưỡng $\text{SR}_0^*$ càng cao → chiến lược phải có Sharpe OOS vượt trội rõ rệt mới không bị coi là may mắn do data snooping.

### 1.3 Walk-Forward Efficiency (WFA Efficiency)
$$\text{WFE} = \frac{\text{OOS Annualized Metric}}{\text{IS Annualized Metric}} \quad (\text{thường dùng Net Sharpe hoặc Net CAGR trên cùng target vol})$$

### 1.4 Probability of Backtest Overfitting (PBO — qua CPCV)
Với mỗi tổ hợp chia train/test $c \in \{1,\dots,S\}$ từ CPCV:
- Chọn cấu hình $n^*$ tối ưu trên tập train $J_c$, lấy thứ hạng tương đối $\bar{\omega}_c \in (0, 1)$ của $n^*$ trên tập test $\bar{J}_c$.
- Tính logit $\lambda_c = \ln\!\left(\frac{\bar{\omega}_c}{1 - \bar{\omega}_c}\right)$.
- $\text{PBO} = P(\lambda_c \le 0) = \frac{1}{S}\sum_{c=1}^S \mathbb{I}(\bar{\omega}_c \le 0.5)$.

---

## 2. Bảng Ngưỡng Kiểm Định Chuẩn (Hard Gates vs Soft Gates)

> - **Hard Gate**: Vỡ ngưỡng `REJECT` → dừng ngay (`REJECT — ARCHIVE`), không mở Holdout.
> - **Soft Gate**: Dưới ngưỡng `PASS` nhưng trên `REJECT` → đưa vào `CONDITIONAL — ITERATE` và phải giải trình rõ rủi ro.

| Hạng mục kiểm định | Loại cổng | Ngưỡng `PASS` (Chuẩn quỹ) | Vùng `CONDITIONAL` | Ngưỡng `REJECT` |
| :--- | :---: | :---: | :---: | :---: |
| **OOS Net Sharpe (Cost `1x`)** | Hard | `≥ 0.7` (Multi-asset / CTA) · `≥ 0.9` (Single/Stat-Arb) | `0.4 – < 0.7` (Multi-asset / CTA) · `0.4 – < 0.9` (Single/Stat-Arb) | `< 0.4` |
| **Cost `2x` Survival (OOS Net Sharpe)** | Hard | `≥ 0.35` (giữ ≥ 50% biên dương) | `> 0.0 – < 0.35` | `≤ 0.0` |
| **Execution Delay `+1 bar`** *(Daily+)* | Soft | Giữ `≥ 60%` OOS Sharpe | `30% – < 60%` | `< 30%` *(nghi leak/fragile)* |
| **Deflated Sharpe Ratio (DSR)** | Hard | `≥ 0.95` *(với `N_trials` trung thực)* | `0.70 – < 0.95` | `< 0.70` |
| **Probability of Backtest Overfitting (PBO)** | Hard | `≤ 0.20` *(20%)* | `> 0.20 – 0.50` *(20% – 50%)* | `> 0.50` |
| **WFA Efficiency (`OOS / IS`)** | Hard | `≥ 0.50` | `0.25 – < 0.50` | `< 0.25` |
| **Tỷ lệ cửa sổ WFA dương** | Soft | `≥ 60%` số cửa sổ OOS | `50% – < 60%` | `< 50%` |
| **Parameter Plateau (±10%–20%)** | Hard | `≥ 70%` điểm lân cận dương & Sharpe giữ `≥ 70%` trung vị vùng | `50% – < 70%` | `< 50%` hoặc đỉnh nhọn cô lập (*spike*) |
| **Outlier Removal (bỏ Top-5% trades)** | Soft/Hard | Mean-Rev/Carry: vẫn dương rõ (`PF > 1.1`); Trend: chứng minh đa xu hướng | Giảm sâu nhưng phân tán nhiều năm | Âm nặng & phụ thuộc 1–2 sự kiện |
| **Block Bootstrap (95% CI Lower Bound)** | Soft | Lower 95% CI Sharpe `> 0` (hoặc P(Sharpe > 0) `≥ 90%`) | P(Sharpe > 0) `75% – < 90%` | P(Sharpe > 0) `< 75%` |
| **Bootstrap 95th-Percentile MaxDD** | Soft | Nằm trong hạn mức chịu đựng của quỹ (ví dụ `≤ 1.5x` Backtest MaxDD) | `> 1.5x – 2.5x` | `> 2.5x` hoặc có kịch bản cháy |
| **True Holdout (mở 1 lần duy nhất)** | Hard | Giữ `≥ 50%` OOS Sharpe & cùng đặc tính drawdown/regime | `> 0% – < 50%` *(cần lý giải chế độ)* | `≤ 0` hoặc vỡ cấu trúc |

---

## 3. Ma Trận Cỡ Mẫu, Lịch Sử & Chế Độ Thị Trường Theo Lớp Tài Sản

| Tham số kiểm định | Crypto 24/7 | Equities / ETF | Futures / FX |
| :--- | :--- | :--- | :--- |
| **Chuẩn hóa năm** | `365` ngày/năm | `252` phiên/năm | `252 – 260` ngày/năm |
| **Độ dài lịch sử tối thiểu (Daily / Swing)** | `≥ 4–5 năm` *(ít nhất 1 chu kỳ bull–bear đầy đủ)* | `≥ 8–10 năm` *(gồm cả bull, bear & vol-shock)* | `≥ 10 năm` *(đa chu kỳ lãi suất/lạm phát)* |
| **Độ dài lịch sử tối thiểu (Intraday 15m–4h)** | `≥ 2–3 năm` *(phủ đủ high-vol & low-vol)* | `≥ 3–5 năm` *(phủ nhiều chế độ VIX)* | `≥ 3–5 năm` *(phủ nhiều chu kỳ thanh khoản)* |
| **Số giao dịch OOS tối thiểu (Single Asset)** | `≥ 60 – 100` trades *(hoặc ≥ 150 nếu intraday)* | `≥ 60 – 100` trades *(hoặc ≥ 150 nếu intraday)* | `≥ 60 – 100` trades *(Trend dài hạn có thể ≥ 40 nếu đa tài sản)* |
| **Số sự kiện/xu hướng độc lập tối thiểu** | `≥ 15 – 20` giai đoạn độc lập (không tính nhồi lệnh trùng 1 sóng) | `≥ 20` sự kiện / chu kỳ tái cân bằng độc lập | `≥ 20` xu hướng/chu kỳ độc lập trên đa nhóm hàng hóa–tiền tệ–lãi suất |
| **Các chế độ thị trường bắt buộc phải cắt lát** | 1) Bull mania · 2) Crypto winter (-60%+) · 3) Sideways/Low-Vol chop · 4) Flash deleveraging | 1) Secular bull · 2) Bear / Rate-hike · 3) Low-Vol grind · 4) Vol-shock / Crash | 1) Macro trend mạnh · 2) Range-bound chop · 3) Carry risk-on · 4) Risk-off flight-to-safety |
| **Chi phí đặc thù phải đưa vào Stress `2x`** | Maker/Taker + Spread/Slippage + **Perp Funding shock** | Commission + Spread/Slippage + **Short Borrow spike** | Commission + Tick slippage + **Roll cost / FX swap stress** |

---

## 4. Quy Tắc Xử Lý Đặc Biệt & Chống Tự Lừa Dối (Anti-Deception Rules)

1. **Tương quan thử nghiệm (`N_eff` vs `N_trials`)**: Không giảm khống `N_trials` một cách tùy tiện để kéo DSR lên. Nếu không ước lượng được `N_eff` từ ma trận tương quan lợi nhuận các thử nghiệm, **MUST** dùng nguyên `N_trials` (bảo thủ hơn).
2. **Độ dài block cho Block Bootstrap**: Đặt block length $L \approx \max(\text{avg holding period}, \text{volatility half-life})$ (ví dụ: 5–20 ngày giao dịch cho chiến lược swing/daily). Không dùng block length `L = 1` (IID shuffle) cho chuỗi lợi nhuận theo ngày vì sẽ đánh giá thấp đuôi Drawdown.
3. **Holdout bị "đốt" (Burned Holdout)**: Ngay khi đã nhìn kết quả Holdout rồi quay lại chỉnh tham số/thêm bộ lọc, tập Holdout đó **mất tư cách Holdout mãi mãi** — bắt buộc phải thu thập dữ liệu Out-of-Time mới (forward paper trading) để làm Holdout thay thế.
4. **Phân biệt Trend-Following Convexity vs Lucky Outlier**: Khi loại top 5% giao dịch trên chiến lược Trend-Following, thay vì chỉ nhìn tổng PnL còn lại, hãy kiểm tra **số năm có lãi** và **độ phân tán của top 10% lệnh thắng** trên các năm và tài sản khác nhau. Nếu 80% lợi nhuận đến từ 1 tài sản trong 1 năm duy nhất → `REJECT` hoặc giảm tỷ trọng nghiên cứu.
