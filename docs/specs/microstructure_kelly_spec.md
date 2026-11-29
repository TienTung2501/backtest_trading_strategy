# SPEC: Microstructure Edge Strategies, 3-Layer Kelly Risk Engine & Validation Protocol

## 1. Mục tiêu
Bổ sung 3 chiến lược dựa trên cấu trúc vi mô thị trường, một cơ chế quản trị rủi ro 3 lớp (hỗ trợ so sánh Fixed Fractional và Rolling Quarter Kelly), và bộ kiểm định chống overfitting vào hệ thống backtest hiện có.

---

## 2. Bất biến thực thi & Chống sai lệch (Execution Invariants)
Mọi chiến lược và bộ khớp lệnh bắt buộc phải thỏa mãn 5 bất biến sau:
- **Zero Look-Ahead Bias:** Chỉ báo và tín hiệu tại nến `t` chỉ sử dụng dữ liệu từ `<= t`. Lệnh phát sinh từ nến `t` chỉ được khớp tại giá `Open` của nến `t + 1`.
- **Conservative Intrabar Resolution:** Nếu trong cùng 1 nến, khoảng `[Low, High]` chạm cả Stop-Loss (SL) và Take-Profit (TP), hệ thống mặc định **SL khớp trước**.
- **Gap Protection:** Tại thời điểm khớp lệnh (`Open` nến `t + 1`), nếu giá đã nhảy vượt qua mức SL dự kiến, hủy tín hiệu (không mở vị thế).
- **Friction & Net R-Multiple:** Mọi giao dịch phải trừ đầy đủ Spread, Commission (mặc định 0.04% mỗi chiều, cấu hình được theo từng tài sản) và Slippage (mặc định 0.02% mỗi chiều). Chỉ số `R-multiple` lưu trong lịch sử lệnh và đưa vào công thức Kelly phải là **R ròng sau phí**:
  - `R_net = Net_PnL / Initial_Risk_Dollars`
- **Deterministic Validation:** Mọi tác vụ lấy mẫu ngẫu nhiên (Monte Carlo) phải nhận `seed` cố định để tái lập được kết quả.

---

## 3. Đặc tả 3 chiến lược (Strategy Contracts)
**Đầu vào chuẩn:** Chuỗi dữ liệu OHLCV khung M15 (hoặc cấu hình được) có timestamp chuẩn UTC.
**Chỉ báo nền chung (tính trượt, không rò rỉ tương lai):** `ATR(14)`, `EMA(50)`, `EMA(200)`, `Bollinger Band Width (20, 2)`, `Donchian Channel (20)` và `Donchian Channel (50)` (dịch lùi 1 nến so với nến hiện tại).

### 3.1. Strategy A — Session Liquidity Sweep
- **Thiết lập vùng thanh khoản:** Trong mỗi ngày UTC, xác định `Asia_High` = `max(High)` và `Asia_Low` = `min(Low)` trong khung `00:00 – 07:00 UTC`.
- **Khung giờ kích hoạt:** Chỉ tìm tín hiệu trong khung `08:00 – 16:00 UTC` (cấu hình được).
- **Quy tắc One-Bullet:** Mỗi ngày chỉ được phép vào tối đa **1 lệnh** cho cạnh `Asia_High` và **1 lệnh** cho cạnh `Asia_Low`.
- **Điều kiện Short:**
  1. `High >= Asia_High + (sweep_buf * ATR14)` (mặc định `sweep_buf = 0.20`).
  2. `Close < Asia_High` (đóng cửa rút ngược vào trong vùng giá).
  3. Lọc xu hướng chính: `Close < EMA200`.
- **Điều kiện Long:** Đối xứng (`Low <= Asia_Low - sweep_buf * ATR14`, `Close > Asia_Low`, `Close > EMA200`).
- **SL / TP:**
  - `SL` đặt ngoài râu nến quét cộng đệm `sl_buf * ATR14` (mặc định `sl_buf = 0.25`).
  - `TP` mặc định tại `2.2R` (hỗ trợ tùy chọn chốt 50% tại `1.5R` và kéo SL về hòa vốn).

### 3.2. Strategy B — Volatility Compression Breakout
- **Điều kiện nén biến động:** Phân vị (percentile rank) của `BB_Width` tại nến `t - 1` trong cửa sổ 120 nến gần nhất phải `< 0.20`.
- **Điều kiện bứt phá:**
  - Thân nến hiện tại mở rộng: `abs(Close - Open) > 0.6 * ATR14`.
  - Long: `Close > Donchian_High_20` và `EMA50 > EMA200`.
  - Short: `Close < Donchian_Low_20` và `EMA50 < EMA200`.
- **SL / TP:** `SL = 1.5 * ATR14`, `TP = 4.5 * ATR14` (R:R cố định 1:3).

### 3.3. Strategy C — Time-Series Momentum
- **Điều kiện vào lệnh:**
  - Long: `Close > Donchian_High_50` và `EMA50 > EMA200`.
  - Short: `Close < Donchian_Low_50` và `EMA50 < EMA200`.
- **SL / Trailing Stop:** Không đặt TP cứng. `SL` ban đầu cách giá vào `2.5 * ATR14`. Sau mỗi nến đóng cửa, cập nhật `Trailing SL` cách `High/Low` nến trước `2.5 * ATR14` và chỉ được dịch theo hướng có lợi.

---

## 4. Đặc tả Quản trị rủi ro 3 lớp (Risk Engine Contract)
Bộ quản trị rủi ro hoạt động độc lập với logic chiến lược, duy trì trạng thái theo dòng thời gian (`Peak_Equity`, `Day_Start_Equity`, danh sách `R_net` lịch sử):

### Lớp 1: Position Sizer (Hỗ trợ 2 chế độ so sánh)
- **Chế độ `fixed`:** Rủi ro cố định `base_risk_pct = 1.0%` trên vốn hiện tại (`Current_Equity`).
- **Chế độ `quarter_kelly`:**
  - Khi số lệnh đã đóng `< 25` (Cold Start): dùng mức rủi ro khởi động `0.5%`.
  - Khi đủ mẫu: lấy cửa sổ trượt `50` lệnh đóng gần nhất (`R_net`), tính:
    - `p` = tỷ lệ lệnh có `R_net > 0`
    - `b` = `mean(R_win) / abs(mean(R_loss))`
    - `f_star = p - (1 - p) / b`
  - Nếu `f_star <= 0` hoặc thiếu dữ liệu thắng/thua: dùng sàn rủi ro. Ngược lại: `risk = f_star * 0.25`.
- **Khóa biên cứng:** Mọi chế độ đều bị kẹp trong `[min_risk_pct = 0.25%, max_risk_pct = 1.25%]`.

### Lớp 2: Drawdown Throttling
- Tính `current_dd = (Peak_Equity - Current_Equity) / Peak_Equity`.
- Nếu `current_dd >= 10%`: ép rủi ro về `min_risk_pct` (`0.25%`) cho đến khi tạo `Peak_Equity` mới.
- Nếu `5% <= current_dd < 10%`: chia đôi mức rủi ro từ Lớp 1 (`max(min_risk_pct, risk * 0.5)`).

### Lớp 3: Circuit Breaker theo ngày
- Nếu `(Day_Start_Equity - Current_Equity) / Day_Start_Equity >= 2.5%`: chặn mở mọi vị thế mới cho đến hết ngày UTC hiện tại (vẫn cho phép đóng lệnh đang mở theo SL/TP).

---

## 5. Đặc tả Kiểm định & Báo cáo (Validation Protocol)
1. **Ma trận chạy thực nghiệm:** Chạy đủ tổ hợp `3 chiến lược x 2 chế độ rủi ro (fixed vs quarter_kelly)`.
2. **Walk-Forward Split:** Chia thời gian theo tỷ lệ `60% In-Sample (IS)` / `40% Out-of-Sample (OOS)`, báo cáo riêng biệt các chỉ số trên cả 2 tập: `Trades`, `Winrate`, `Expectancy (R_net)`, `Profit Factor`, `CAGR`, `Sharpe`, `Max DD`.
3. **Parameter Plateau Sensitivity:** Quét lưới tham số cho Strategy A (`sweep_buf` trong `[0.10, 0.15, 0.20, 0.25, 0.30]` và `sl_buf` trong `[0.15, 0.20, 0.25, 0.30, 0.35]`) và xuất bảng `Expectancy (R_net)` để kiểm tra vùng ổn định.
4. **Monte Carlo Stress-Test:** Bootstrap có hoàn lại `1.000` lần trên chuỗi `R_net` để tính `Max DD phân vị 95% (MC 95% DD)` và xác suất chạm mức drawdown `15%`.
5. **Portfolio Correlation:** Tính ma trận tương quan lợi nhuận ngày (Daily Return Correlation) giữa 3 chiến lược và hiệu suất tổng hợp khi chạy song song.

---

## 6. Tiêu chí nghiệm thu (Acceptance Tests)
Hệ thống sau khi tích hợp bắt buộc có unit test chứng minh:
1. **No Look-Ahead Test:** Thay đổi dữ liệu OHLCV từ nến `t + 1` trở đi không làm thay đổi bất kỳ tín hiệu nào tại thời điểm `<= t`.
2. **SL-before-TP Test:** Nến chứa cả SL và TP luôn đóng lệnh với lý do `SL`.
3. **Risk Engine Test:** Kiểm chứng chính xác công thức Rolling Quarter Kelly, chặn biên `[0.25%, 1.25%]`, cơ chế giảm tốc tại mức DD 5% và 10%, và chặn lệnh mới khi chạm giới hạn lỗ ngày 2.5%.