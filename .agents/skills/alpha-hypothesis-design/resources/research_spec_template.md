# Pre-Registered Alpha Research Specification Template

> Hoàn tất và khóa tài liệu này **trước khi chạy bất kỳ backtest hoặc tối ưu tham số nào**. Mọi thay đổi sau khi nhìn thấy kết quả OOS đều phải nâng phiên bản (`v1.1`, `v1.2`) và cộng dồn vào `N_trials`.

---

## 1. Metadata & Governance
- **Hypothesis ID**: `HYP-YYYYMMDD-NNN`
- **Version**: `v1.0 (Pre-Registered)`
- **Author / Reviewer**: `<Tên / Agent>`
- **Target Asset Class**: `Crypto 24/7` | `Equities/ETF` | `Futures` | `FX` | `Multi-Asset`
- **Strategy Archetype**: `Trend-Following` | `Mean-Reversion` | `Carry / Funding` | `Cross-Sectional Momentum` | `Stat-Arb` | `Volatility`
- **Expected Holding Horizon**: `<Intraday / Multi-day / Multi-week / Multi-month>`
- **Status**: `SPEC_DRAFT` | `SPEC_APPROVED` | `ARCHIVED`

---

## 2. Codebase Self-Discovery & Infrastructure Gap Check

| Thành phần chuẩn ngành | Trạng thái trong codebase hiện hành | Khoảng trống (Gap) & cách xử lý tạm |
| :--- | :--- | :--- |
| Market Data Store (UTC, PIT, corporate actions, funding) | `<Mô tả ngắn>` | `<Gap / Mitigation>` |
| Signal / Forecast Layer (tách biệt sizing & allocation) | `<Mô tả ngắn>` | `<Gap / Mitigation>` |
| Execution & Cost Simulator (spread, slippage, gap, holding cost) | `<Mô tả ngắn>` | `<Gap / Mitigation>` |
| Validation & Trial Tracker (Holdout lock, `N_trials` log) | `<Mô tả ngắn>` | `<Gap / Mitigation>` |

---

## 3. Economic Rationale & Failure Modes
- **Core Hypothesis (1–3 câu)**: `<Mô tả hành vi thị trường/dòng tiền tạo ra kỳ vọng dương>`
- **Who is on the other side? (Nguồn gốc edge)**: `<Risk Premia / Behavioral / Structural Flow / Liquidity Provision>`
- **Why does the edge persist? (Rào cản bị arbitrage hết)**: `<Giới hạn vốn, rủi ro đuôi, ràng buộc thể chế, chi phí cơ sở hạ tầng...>`
- **Expected Adverse Regimes (Khi nào chiến lược dự kiến lỗ)**:
  1. `<Chế độ thị trường bất lợi 1>`
  2. `<Chế độ thị trường bất lợi 2>`
- **Benchmark So Sánh**: `<Buy & Hold tài sản / Equal-Weight Universe / Risk-Free + Cash / Category Index>`

---

## 4. Universe, Asset-Class & Data Contract
- **Universe Selection Rule (Point-in-Time)**: `<Quy tắc chọn tài sản theo lịch sử, không dùng danh sách hiện tại nhìn ngược>`
- **Liquidity Filter**: `<Ví dụ: 30d median dollar volume >= $X; max participation rate <= Y% bar volume>`
- **Bar Frequency & Alignment**: `<Signal TF, Execution TF, HTF causal lag rule>`
- **Annualization Convention**: `<Crypto: 365 | Equities: 252 | Futures/FX: 252–260>`
- **Asset-Class Specific Adjustments**:
  - *Crypto 24/7*: `<Spot vs Perp, funding rate source, stablecoin/exchange filter>`
  - *Equities/ETF*: `<Split/dividend total return vs raw price, delisted inclusion, short borrow assumption>`
  - *Futures/FX*: `<Roll rule, back-adjusted signal vs actual PnL & roll cost, swap/carry>`

---

## 5. Strategy Architecture Specification (Separated Layers)
- **Signal / Forecast Definition**:
  - Công thức / logic nhân quả tại `close[t]`: `<Mô tả rõ biến đầu vào, không look-ahead>`
  - Tập tham số cốt lõi (≤ 5 bậc tự do) & dải giá trị có cơ sở kinh tế:
    - `param_1`: `<giá trị cơ sở>` — dải thử nghiệm: `[min, max]` (lý do kinh tế)
    - `param_2`: `<giá trị cơ sở>` — dải thử nghiệm: `[min, max]` (lý do kinh tế)
- **Baseline Position Sizing (Tách riêng để đo Raw Edge)**:
  - `<Ví dụ: Constant volatility target 10% annualized dùng EWMA/ATR causal tại t, cap leverage <= X>`
- **Execution Assumption**:
  - Khớp lệnh sớm nhất tại: `open[t+1]` (hoặc VWAP/TWAP cửa sổ sau tín hiệu).
  - Intrabar SL/TP collision rule: `Worst-case (SL before TP)`.
  - Gap-through stop rule: `Fill at gapped Open + slippage`.

---

## 6. Cost Model Assumptions (Pre-Registered)

| Hạng mục chi phí | Kịch bản Cơ sở (`1x`) | Kịch bản Stress (`2x`) | Ghi chú theo lớp tài sản |
| :--- | :---: | :---: | :--- |
| Commission (per side) | `<bps / $/contract>` | `<2x>` | `<Maker/Taker hoặc broker tier>` |
| Half-Spread + Slippage (per side) | `<bps / ticks>` | `<2x>` | `<Phụ thuộc thanh khoản/vol>` |
| Market Impact (nếu vốn lớn) | `<model / bps>` | `<2x>` | `<Theo participation rate>` |
| Holding Cost (Funding / Borrow / Roll) | `<tỷ lệ / dữ liệu lịch sử>` | `<stress>` | `<Bắt buộc cho Perp / Short / Futures>` |

---

## 7. Data Split, Validation Plan & Trial Budget
- **In-Sample (IS)**: `YYYY-MM-DD` → `YYYY-MM-DD` (`<X%>`)
- **Out-of-Sample / Validation (OOS)**: `YYYY-MM-DD` → `YYYY-MM-DD` (`<Y%>`) — phương pháp: `<Walk-Forward / Purged K-Fold / CPCV>`
- **True Holdout (SEALED)**: `YYYY-MM-DD` → `YYYY-MM-DD` (`<Z% ≥ 15%>`) — **Chỉ mở 1 lần sau khi pass toàn bộ audit & validation**.
- **Trial Budget (`N_trials` Max)**: `<Ví dụ: 15–30 cấu hình>` (đã bao gồm mọi biến thể tín hiệu, bộ lọc và lưới tham số).
- **Trial Log Location**: `<Đường dẫn/nơi lưu nhật ký thử nghiệm trong dự án>`

---

## 8. Pre-Registered Pass/Fail & Kill Criteria

| Tiêu chí OOS | Ngưỡng PASS tối thiểu | Ngưỡng KILL (Loại ngay) |
| :--- | :--- | :--- |
| Net Sharpe Ratio (OOS, Cost `1x`) | `>= <ví dụ 0.8>` | `< <ví dụ 0.3>` |
| Cost `2x` Survival (OOS Net Sharpe) | `>= <ví dụ 0.4>` (dương rõ rệt) | `<= 0.0` |
| Max Drawdown (MTM, chuẩn hóa cùng target vol) | `<= <ví dụ 20%–25%>` | `> <ví dụ 35%>` |
| WFA Efficiency (`OOS / IS`) | `>= 0.50` | `< 0.25` |
| Parameter Plateau (±10%–20%) | `>= 70%` điểm lân cận giữ biên dương | Đỉnh nhọn cô lập (*spike*) |
| Sample Size (Trades / Independent Bets) | `>= <ngưỡng theo tần suất>` | Không đủ ý nghĩa thống kê |
| Outlier Dependency (bỏ Top-5% trades) | Vẫn dương / giải thích được theo convexity | Âm nặng, phụ thuộc 1–2 sự kiện |
| Deflated Sharpe / PBO | `DSR >= 0.95` & `PBO <= 0.20` | `PBO > 0.50` |

### Kill Criteria bổ sung (Bắt buộc loại/đóng giả thuyết)
- Phát hiện bất kỳ look-ahead bias hoặc leakage nào không thể giữ nguyên edge sau khi sửa.
- Hiệu suất dương chỉ tồn tại trong 1 chế độ thị trường duy nhất trong khi cháy/gãy cấu trúc ở các chế độ còn lại.
- Mở Holdout và hiệu suất sụp đổ dưới ngưỡng tối thiểu → **KHÔNG** chỉnh tham số để thử lại trên cùng tập Holdout.

---

## 9. Sign-Off
- [ ] Đã hoàn thành Self-Discovery & Gap Check.
- [ ] Đã khóa IS / OOS / True Holdout và `N_trials` trước khi chạy backtest đầu tiên.
- **Quyết định**: `SPEC_APPROVED` / `SPEC_DRAFT` — Ngày: `YYYY-MM-DD`
