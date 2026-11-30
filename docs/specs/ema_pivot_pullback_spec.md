# SPEC: Chiến Lược EMA Pivot Pullback (`ema_pivot_pullback`)

> **Trạng thái:** Implemented (v1.0 — Verified 2026-11-29 | `54/54` tests PASS | Review `READY_TO_COMMIT`)
> **Nguồn tham chiếu:** Pine Script v5 `"EMA & Trend Pro"` + Yêu cầu đặc tả Pullback Price Action
> **Nền tảng đích:** `QuantSystem` (`BaseStrategy` + `BacktestEngine`, Clean Architecture)

---

## 1. Mục tiêu & Triết lý Thiết kế

Xây dựng chiến lược **EMA Pivot Pullback** tái sử dụng cơ chế xác định xu hướng (`EMA 10 / EMA 89`) và mức đỉnh/đáy ngang (`pivothigh / pivotlow`) từ script Pine v5 gốc, kết hợp bộ lọc **Pullback + Đường EMA 20/50 + Price Action (Pinbar / Engulfing)** với tỷ lệ cố định **R:R = 3.5**.

Chiến lược phục vụ **2 mục tiêu song song**:
1. **Backtest định lượng 100% tự động:** Đo lường tần suất xuất hiện setup, winrate, expectancy ($R_{\text{net}}$), profit factor và drawdown khi để máy chạy hoàn toàn tự động.
2. **Bộ lọc nhiễu & Hỗ trợ kiểm chứng thủ công (Machine Filter + Human Verification):** Cung cấp **Phễu chẩn đoán tín hiệu (Signal Funnel)** và **Setup Audit Log** chi tiết để trader mở chart kiểm tra từng setup, rà soát edge cases và đánh giá mức độ định lượng hóa thực tế của chiến lược.

---

## 2. Bất biến Thực thi & Chống Sai lệch (Execution Invariants)

Mọi triển khai phải tuân thủ nghiêm ngặt các bất biến của `QuantSystem`:

1. **Zero Look-Ahead Bias (Đặc biệt chú ý Pivot):**
   - `pivothigh(high, left=5, right=5)` tại chỉ số đỉnh `p` **chỉ được xác nhận tại nến `t = p + 5`** (sau khi đủ 5 nến bên phải đã đóng cửa). Tuyệt đối không gán giá trị pivot ngược về bar `p` khi đưa vào vòng lặp sinh tín hiệu.
   - Mọi EMA (`10, 20, 50, 89, 200`), ATR (`14`) và trạng thái cấu trúc tại nến `t` chỉ sử dụng dữ liệu `<= t`.
   - Tín hiệu phát sinh tại thời điểm đóng cửa nến `t` được khớp lệnh ở `Open` của nến `t + 1` (`execution_mode = "next_bar_open"`).
2. **Conservative Intrabar Resolution:** Nếu trong cùng 1 nến, khoảng `[Low, High]` chạm cả `SL` và `TP`, `BacktestEngine` mặc định **khớp `SL` trước**.
3. **Gap Protection:** Tại thời điểm khớp lệnh `Open[t + 1]`, nếu giá mở cửa đã nhảy vượt qua mức `SL` dự kiến, hủy tín hiệu (`enable_gap_protection = True`).
4. **No Pyramiding:** Mặc định giữ tối đa **1 vị thế** tại một thời điểm (`max_positions = 1`).
5. **Xử lý Edge Cases số học:** Bỏ qua nến có dữ liệu `NaN`, biên độ `High - Low <= 0`, hoặc khoảng cách rủi ro `risk_dist <= 0` (tránh chia cho 0 và lệnh SL sai chiều).

---

## 3. Chỉ báo Nền & Xác định Xu hướng (Kế thừa Pine Script gốc)

**Đầu vào chuẩn:** DataFrame OHLCV (`open`, `high`, `low`, `close`, `volume`), index chuẩn UTC, sắp xếp tăng dần theo thời gian.

### 3.1. Chỉ báo tính trước (`calculate_indicators`)
- **EMA:** `ema_10`, `ema_20`, `ema_50`, `ema_89`, `ema_200` tính theo `close` bằng công thức chuẩn TradingView (`ewm(span=n, adjust=False)`).
- **ATR:** `atr_14` tính theo Wilder's RMA (`alpha = 1 / 14`) để đồng bộ với `ta.atr(14)` trên TradingView (dùng cho diagnostics và tùy chọn buffer/guardrail).
- **Pivot Đỉnh / Đáy nhân quả (`pivot_left = 5`, `pivot_right = 5`):**
  - Tại nến xác nhận `t` (tương ứng với đỉnh/đáy ứng viên `p = t - pivot_right`, yêu cầu `p >= pivot_left`):
    - Cửa sổ xét: `[p - pivot_left, p + pivot_right]`.
    - `confirmed_pivot_high[t] = high[p]` nếu `high[p]` là cực đại nghiêm ngặt trên toàn cửa sổ (hoặc lớn hơn nghiêm ngặt bên trái và `>=` bên phải, cấu hình theo chuẩn TradingView); ngược lại `NaN`.
    - `confirmed_pivot_low[t] = low[p]` nếu `low[p]` là cực tiểu tương ứng trên toàn cửa sổ; ngược lại `NaN`.

### 3.2. Trạng thái Xu hướng (`trend_state`)
Tái sử dụng chính xác logic Pine Script gốc:
- Khởi tạo `trend_state = 0`.
- Tại mỗi nến `t >= 1`:
  - **Crossover (Uptrend):** Nếu `ema_10[t] > ema_89[t]` và `ema_10[t-1] <= ema_89[t-1]` $\Rightarrow$ `trend_state = +1`.
  - **Crossunder (Downtrend):** Nếu `ema_10[t] < ema_89[t]` và `ema_10[t-1] >= ema_89[t-1]` $\Rightarrow$ `trend_state = -1`.
  - Ngược lại: giữ nguyên `trend_state` của nến `t - 1`.
- **Reset khi đổi xu hướng:** Mỗi khi xảy ra `crossover` hoặc `crossunder`, reset toàn bộ mức theo dõi hiện tại về rỗng (`None`).

---

## 4. Vòng đời Cấu trúc & Chờ Pullback (Structure-Based Lifecycle)

### 4.1. Vấn đề của Pine Script gốc & Giải pháp thay thế giới hạn `N` nến cứng
Trong script Pine gốc, biến `active_level` vừa dùng để vẽ đỉnh/đáy mới nhất, vừa dùng để check phá vỡ. Nếu giữ nguyên 1 biến duy nhất sẽ phát sinh **lỗi cấu trúc nghiêm trọng cho Pullback**:
> Khi giá phá lên `pivot_high_1` $\rightarrow$ tăng tạo đỉnh sóng mới `pivot_high_2` $\rightarrow$ rồi bắt đầu hồi xuống về `pivot_high_1`, thì ngay lúc `pivot_high_2` xác nhận (sau 5 nến), script gốc sẽ **ghi đè `active_level := pivot_high_2`**, xóa mất đường `pivot_high_1` trước khi giá kịp hồi về!

Đồng thời, việc **fix cứng tối đa `N` nến chờ pullback** dễ gây nhiễu hoặc overfit vì độ dài nhịp hồi thay đổi mạnh theo khung thời gian và chế độ biến động.

**Giải pháp khuyến nghị trong Spec:** Tách làm **2 mức độc lập** (`candidate_level` và `broken_level`) kết hợp **vòng đời vô hiệu hóa dựa trên cấu trúc thị trường (Structure-Based Invalidation)** — mặc định **không giới hạn cứng `N` nến** (`max_pullback_bars = None`).

### 4.2. Sơ đồ Máy trạng thái (State Machine)

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> ARMED: Có pivot mới thuận trend_state\n(gán candidate_level)
    ARMED --> ARMED: Có pivot mới cùng trend (chưa phá)\n(cập nhật candidate_level)
    ARMED --> WAITING_PULLBACK: Xảy ra Breakout qua candidate_level\n(khóa broken_level = candidate_level)
    WAITING_PULLBACK --> WAITING_PULLBACK: Pivot mới hình thành nhưng CHƯA bị phá\n(giữ nguyên broken_level cũ)
    WAITING_PULLBACK --> WAITING_PULLBACK: Pivot mới hình thành VÀ BỊ PHÁ vỡ\n(Rollover: cập nhật broken_level mới)
    WAITING_PULLBACK --> CONSUMED: Thỏa Line-Body + Pinbar/Engulfing\n(Phát Signal vào lệnh)
    WAITING_PULLBACK --> IDLE: Gãy cấu trúc (Invalidation)\nhoặc Trend Flip (EMA 10 cắt 89)
    ARMED --> IDLE: Trend Flip (EMA 10 cắt 89)
    CONSUMED --> ARMED: Có pivot mới thuận trend_state
    CONSUMED --> IDLE: Trend Flip (EMA 10 cắt 89)
```

### 4.3. Quy tắc chuyển trạng thái chi tiết

1. **Cập nhật `candidate_level` (tương đương `active_level` trong Pine):**
   - Nếu `trend_state == +1` và `not isnan(confirmed_pivot_high[t])`:
     - `candidate_level = confirmed_pivot_high[t]`, `candidate_broken = False`.
   - Nếu `trend_state == -1` và `not isnan(confirmed_pivot_low[t])`:
     - `candidate_level = confirmed_pivot_low[t]`, `candidate_broken = False`.
2. **Phát hiện Phá vỡ (Breakout Detection):**
   - Chỉ kiểm tra khi `candidate_level is not None` và `not candidate_broken`:
   - **Break Up (`trend_state == +1`):**
     - `use_wick_break = False` *(mặc định)*: `close[t] > candidate_level` **AND** `close[t-1] <= candidate_level`.
     - `use_wick_break = True`: `high[t] > candidate_level` **AND** `high[t-1] <= candidate_level`.
   - **Break Down (`trend_state == -1`):**
     - `use_wick_break = False` *(mặc định)*: `close[t] < candidate_level` **AND** `close[t-1] >= candidate_level`.
     - `use_wick_break = True`: `low[t] < candidate_level` **AND** `low[t-1] >= candidate_level`.
   - Khi phá vỡ xảy ra:
     - `candidate_broken = True`
     - **Khóa mức chờ hồi về:** `broken_level = candidate_level`, `breakout_bar_idx = t`, `breakout_ts = timestamp[t]`, `state = WAITING_PULLBACK`.
     - *(Nếu đang ở `WAITING_PULLBACK` của mức cũ mà một `candidate_level` mới vừa bị phá vỡ cùng xu hướng $\rightarrow$ tự động **Rollover** sang `broken_level` mới vì cấu trúc đã nâng bậc.)*
3. **Điều kiện Vô hiệu hóa Setup (`WAITING_PULLBACK` $\rightarrow$ `IDLE`):**
   - **Luôn áp dụng:** Đảo chiều xu hướng (`EMA 10` cắt ngược `EMA 89`).
   - **Vô hiệu hóa theo cấu trúc giá (`invalidation_mode`, cấu hình được để so sánh khi kiểm nghiệm):**
     - `"ema50_and_level"` *(Khuyến nghị mặc định)*: Hủy setup khi có nến đóng cửa gãy đồng thời cả đường đã phá lẫn `EMA 50`:
       - Long: `close[t] < broken_level` **AND** `close[t] < ema_50[t]`.
       - Short: `close[t] > broken_level` **AND** `close[t] > ema_50[t]`.
     - `"strict_level"` *(alias `"level_only"`)*: Hủy ngay khi bất kỳ nến nào sau breakout đóng cửa quay ngược vào trong `broken_level` (`close[t] < broken_level` cho Long; `close[t] > broken_level` cho Short).
     - `"ema20_ema50_cross"`: Hủy setup khi `EMA 20` cắt ngược `EMA 50` theo chiều xu hướng (`ema_20[t] < ema_50[t]` cho Long; `ema_20[t] > ema_50[t]` cho Short).
     - `"trend_only"`: Chỉ hủy khi `EMA 10` cắt ngược `EMA 89` (dùng để khảo sát trần tối đa số lần chạm setup).
   - **Tùy chọn phụ:** `max_pullback_bars: Optional[int] = None` (mặc định tắt — không giới hạn cứng `N` nến; chỉ dùng nếu sau này muốn kiểm tra nhạy cảm tham số).
4. **Quy tắc One-Shot per Breakout:**
   - Mỗi mức `broken_level` chỉ phát tối đa **1 tín hiệu** (`state` chuyển sang `CONSUMED` sau khi phát tín hiệu) để tránh vào nhiều lệnh liên tiếp ở cùng 1 vùng giá.

---

## 5. Điều kiện Vào lệnh: Hợp điều kiện Đường & Price Action

Chỉ xét tìm tín hiệu khi `state == WAITING_PULLBACK` và `t > breakout_bar_idx` (ít nhất 1 nến sau nến phá vỡ).

Đặt cho nến hiện tại `t`:
- $L = \text{broken\_level}$
- $\text{body\_top}_t = \max(\text{Open}_t, \text{Close}_t)$
- $\text{body\_bottom}_t = \min(\text{Open}_t, \text{Close}_t)$
- $\text{range}_t = \text{High}_t - \text{Low}_t$ (bắt buộc $> 0$)
- $\text{body}_t = |\text{Close}_t - \text{Open}_t|$
- $\text{upper\_wick}_t = \text{High}_t - \text{body\_top}_t$
- $\text{lower\_wick}_t = \text{body\_bottom}_t - \text{Low}_t$

### 5.1. Điều kiện Hợp đường & Vị trí Thân nến (Line-Body Constraint)

Không dùng "vùng hợp lưu" theo khoảng cách ATR mà dùng **hợp điều kiện trực tiếp theo đường** (cả đường đỉnh/đáy `L` lẫn đường `EMA 20` hoặc `EMA 50` đều bị râu nến chạm tới, trong khi **toàn bộ thân nến** nằm hoàn toàn ở đúng phía xu hướng của cả hai đường đó):

- **Chiều LONG (`trend_state == +1`):**
  1. **Với đường Đỉnh cũ $L$:**
     $$\text{Low}_t \le L + \epsilon \quad \text{AND} \quad \text{body\_bottom}_t \ge L$$
  2. **Với đường EMA 20 hoặc EMA 50 (ít nhất 1 trong 2 thỏa):**
     - Điều kiện EMA 20: $\quad \text{Low}_t \le \text{EMA20}_t + \epsilon \quad \text{AND} \quad \text{body\_bottom}_t \ge \text{EMA20}_t$
     - Điều kiện EMA 50: $\quad \text{Low}_t \le \text{EMA50}_t + \epsilon \quad \text{AND} \quad \text{body\_bottom}_t \ge \text{EMA50}_t$

- **Chiều SHORT (`trend_state == -1`) — đối xứng hoàn toàn:**
  1. **Với đường Đáy cũ $L$:**
     $$\text{High}_t \ge L - \epsilon \quad \text{AND} \quad \text{body\_top}_t \le L$$
  2. **Với đường EMA 20 hoặc EMA 50 (ít nhất 1 trong 2 thỏa):**
     - Điều kiện EMA 20: $\quad \text{High}_t \ge \text{EMA20}_t - \epsilon \quad \text{AND} \quad \text{body\_top}_t \le \text{EMA20}_t$
     - Điều kiện EMA 50: $\quad \text{High}_t \ge \text{EMA50}_t - \epsilon \quad \text{AND} \quad \text{body\_top}_t \le \text{EMA50}_t$

Trong đó:
- $\epsilon = \text{touch\_tolerance\_atr} \times \text{ATR14}_t$, **mặc định `touch_tolerance_atr = 0.0`** (chạm đúng đường tuyệt đối theo yêu cầu). Tham số này mở sẵn để phục vụ nghiên cứu so sánh edge case (khi giá dừng sát đường chỉ thiếu vài tick).

> [!NOTE]
> **Ghi chú Edge Case hình học cho mẫu hình Engulfing (2 nến):**
> Với **Pinbar**, râu nến dài nên việc cả $L$ và $\text{EMA20/50}$ cùng nằm trên râu (trong khi thân nằm phía trên/dưới) xảy ra rất tự nhiên.
> Tuy nhiên với **Engulfing**, nến nhấn chìm `t` thường có thân dài và râu ngắn, hoặc cây nến `t - 1` mới là cây chọc râu xuống chạm đường. Để vừa đúng tuyệt đối đặc tả của bạn, vừa dễ khảo sát tần suất:
> - **Mặc định (`engulfing_touch_scope = "signal_bar"`):** Áp dụng chặt công thức trên cho chính cây nến `t`.
> - **Tùy chọn so sánh (`engulfing_touch_scope = "pattern_pair"`):** Điều kiện chạm đường xét trên râu của cụm 2 nến ($\min(\text{Low}_{t-1}, \text{Low}_t)$ cho Long / $\max(\text{High}_{t-1}, \text{High}_t)$ cho Short), trong khi điều kiện toàn bộ thân nến nằm trên/dưới vẫn kiểm tra chặt trên cây nến tín hiệu `t`.

### 5.2. Điều kiện Mẫu hình Price Action (`Pinbar` OR `Engulfing`)

Nến `t` phải thỏa **ít nhất một** trong hai mẫu hình sau theo đúng chiều `trend_state`:

#### A. Pinbar
- **Bullish Pinbar (Long):**
  1. $\text{lower\_wick}_t / \text{range}_t \ge \text{pinbar\_min\_wick\_ratio}$ *(mặc định `0.60`)*
  2. $\text{body}_t / \text{range}_t \le \text{pinbar\_max\_body\_ratio}$ *(mặc định `0.30`)*
  3. $\text{upper\_wick}_t / \text{range}_t \le \text{pinbar\_max\_opp\_wick\_ratio}$ *(mặc định `0.20`)*
  4. $\text{lower\_wick}_t \ge \text{pinbar\_wick\_to\_body\_min} \times \max(\text{body}_t, 10^{-9})$ *(mặc định `2.0`)*
  5. Nếu `pinbar_require_directional_close = True` *(mặc định `False`)*: yêu cầu thêm $\text{Close}_t \ge \text{Open}_t$.
- **Bearish Pinbar (Short):** Đối xứng hoàn toàn (đổi vai trò `upper_wick_t` và `lower_wick_t`; nếu bật `pinbar_require_directional_close` thì yêu cầu $\text{Close}_t \le \text{Open}_t$).

#### B. Engulfing (Nhấn chìm)
- **Bullish Engulfing (Long):**
  1. Nếu `engulfing_require_opposite_prev = True` *(mặc định `True`)*: nến trước giảm ($\text{Close}_{t-1} < \text{Open}_{t-1}$).
  2. Nến hiện tại tăng: $\text{Close}_t > \text{Open}_t$.
  3. Thân nến `t` bao trùm thân nến `t - 1`:
     $$\text{Open}_t \le \text{body\_bottom}_{t-1} \quad \text{AND} \quad \text{Close}_t \ge \text{body\_top}_{t-1} \quad \text{AND} \quad \text{body}_t > \text{body}_{t-1}$$
  4. Thân nến đủ mạnh (tránh nuốt Doji siêu nhỏ): $\text{body}_t / \text{range}_t \ge \text{engulfing\_min\_body\_ratio}$ *(mặc định `0.50`)*.
- **Bearish Engulfing (Short):** Đối xứng hoàn toàn (nến trước tăng $\text{Close}_{t-1} > \text{Open}_{t-1}$, nến hiện tại giảm $\text{Close}_t < \text{Open}_t$, $\text{Open}_t \ge \text{body\_top}_{t-1}$, $\text{Close}_t \le \text{body\_bottom}_{t-1}$, $\text{body}_t > \text{body}_{t-1}$, $\text{body}_t / \text{range}_t \ge 0.50$).

---

## 6. Quản trị Lệnh: Stop Loss (SL) & Take Profit (TP)

Chiến lược sử dụng **Fixed SL & Fixed TP** với tỷ lệ **R:R = 3.5** (không áp dụng Trailing SL hay Donchian Exit để đo thuần hiệu quả setup; tỷ lệ thắng hòa vốn lý thuyết trước phí là $1 / (1 + 3.5) \approx 22.22\%$).

### 6.1. Công thức SL & TP
Gọi giá tham chiếu tại thời điểm phát sinh tín hiệu là $P_{\text{ref}} = \text{Close}_t$, đệm SL tùy chọn $\delta = \text{sl\_buffer\_atr} \times \text{ATR14}_t$ *(mặc định `sl_buffer_atr = 0.0`)*.

| Chế độ SL (`sl_mode`) | Chiều Long | Chiều Short |
|---|---|---|
| **`"candle_extreme"`** *(Mặc định — đặt SL đúng đáy/đỉnh râu nến)* | $\text{SL} = \text{Low}_t - \delta$<br>$R = P_{\text{ref}} - \text{SL}$<br>$\text{TP} = P_{\text{ref}} + 3.5 \times R$ | $\text{SL} = \text{High}_t + \delta$<br>$R = \text{SL} - P_{\text{ref}}$<br>$\text{TP} = P_{\text{ref}} - 3.5 \times R$ |
| **`"full_candle_range"`** *(Biến thể — khoảng cách SL bằng đúng toàn bộ chiều dài cây nến $\text{High}_t - \text{Low}_t$)* | $R = (\text{High}_t - \text{Low}_t) + \delta$<br>$\text{SL} = P_{\text{ref}} - R$<br>$\text{TP} = P_{\text{ref}} + 3.5 \times R$ | $R = (\text{High}_t - \text{Low}_t) + \delta$<br>$\text{SL} = P_{\text{ref}} + R$<br>$\text{TP} = P_{\text{ref}} - 3.5 \times R$ |

> [!NOTE]
> **Quyết định mặc định cho `sl_mode` (đã xác nhận qua thực nghiệm Stage T):**
> Với Pinbar tăng đóng sát đỉnh ($\text{Close}_t \approx \text{High}_t$), hai công thức `"candle_extreme"` và `"full_candle_range"` cho mức `SL` gần như **trùng nhau**. Chúng chỉ khác khi cây nến tín hiệu có râu ngược chiều dài (lúc đó `"candle_extreme"` đặt SL ngay sát đáy râu dưới, còn `"full_candle_range"` dời SL sâu thêm đúng bằng độ dài râu trên). Chiến lược giữ **`"candle_extreme"` làm mặc định** và hỗ trợ chuyển sang `"full_candle_range"` khi nghiên cứu các khung nhiều râu quét (như khung `4h`).

### 6.2. Điều kiện bảo vệ & Thoát lệnh
- **Guardrail khoảng rủi ro:** Bỏ qua tín hiệu nếu $R \le 0$ hoặc $R < \text{min\_risk\_atr} \times \text{ATR14}_t$ *(mặc định `min_risk_atr = 0.0`)*.
- **Thoát lệnh:** Chỉ đóng khi chạm `SL`, chạm `TP`, hoặc hết dữ liệu backtest (`end_of_backtest`). Tùy chọn `exit_on_trend_flip = False` *(mặc định tắt để giữ nguyên vẹn thống kê R:R = 3.5)*.

---

## 7. Chẩn đoán Phễu lọc & Audit Log (Phục vụ Human Verification)

Để đáp ứng mục tiêu **kiểm nghiệm tỷ lệ setup khi dùng máy 100%, phát hiện edge cases và verify thủ công**, chiến lược lưu và xuất đầy đủ `BacktestResult.strategy_diagnostics` (qua `strategy.get_diagnostics()`) và `TradeRecord.metadata` (từ `Signal.metadata`), đồng thời CLI `_single_payload()` tự động ghi vào file `results/<run_dir>/<run_slug>_summary.json`.

### 7.1. Schema Phễu đếm tín hiệu (`strategy_diagnostics`)
Ghi nhận lũy kế qua toàn bộ giai đoạn backtest (sau `warmup_bars`, 100% JSON-serializable):

| Nhóm / Bước | Tên trường | Kiểu / Cấu trúc | Ý nghĩa phân tích |
|---|---|---|---|
| 0 | `total_bars` | `int` | Tổng số nến chạy thực tế sau warmup |
| 1 | `trend_flips` | `int` | Số lần `EMA 10` cắt `EMA 89` |
| 2 | `pivots_confirmed` | `int` | Số đỉnh/đáy được xác nhận thuận xu hướng |
| 3 | `breakouts_triggered` / `breakouts_long` / `breakouts_short` | `int` | Tổng số lần phá vỡ và tách theo chiều Long/Short |
| 4a | `invalidated_trend` | `int` | Số setup hủy do đảo chiều `EMA 10 / 89` |
| 4b | `invalidated_structure` | `int` | Số setup hủy do gãy cấu trúc (`invalidation_mode`) |
| 4c | `invalidated_timeout` | `int` | Số setup hủy do vượt `max_pullback_bars` (khi bật) |
| 4d | `rollovers` | `int` | Số setup nâng cấp lên `broken_level` mới |
| 5 | `pullback_level_touches` | `int` | Số nến hồi chạm `broken_level` |
| 6 | `pullback_line_body_passed` | `int` | Số nến thỏa **đồng thời** chạm `broken_level` + `EMA 20/50` và toàn thân nằm đúng phía |
| 7 | `signals_pinbar` / `signals_engulfing` / `signals_both` / `signals_total` / `signals_long` / `signals_short` | `int` | Số tín hiệu cuối cùng theo từng mẫu hình (kể cả nến thỏa đồng thời cả 2 mẫu hình) và theo chiều |
| 8a | `signals_rejected_risk_guardrail` | `int` | Số tín hiệu bị loại do `risk_dist <= 0` hoặc `< min_risk_atr * ATR14` |
| 8b | `signals_rejected_by_engine` / `signals_rejected_by_engine_total` | `Dict[str, int]` / `int` | Số tín hiệu bị `BacktestEngine` từ chối tách theo lý do (`gap_protection`, `max_positions`, ...) và tổng |
| 9a | `near_miss_counts` | `Dict[str, int]` | Đếm từng lý do bị loại sau khi chạm `broken_level`: `body_crossed_level`, `no_ema_touch`, `body_crossed_ema`, `no_pa_pattern`, `invalid_sl_tp` |
| 9b | `conversion_rates` | `Dict[str, float]` | Tỷ lệ chuyển đổi phễu: `touch_to_line_body`, `line_body_to_signal`, `breakout_to_signal` |
| 9c | `bars_since_breakout_stats` | `Dict[str, Any]` | Phân phối thời gian chờ pullback: `count`, `min`, `p25`, `median`, `mean`, `p75`, `p90`, `max`, `histogram` (`1_5`, `6_10`, `11_20`, `21_50`, `51_plus`) |
| 9d | `final_state` | `Dict[str, Any]` | Trạng thái máy lúc kết thúc backtest: `state`, `trend_state`, `candidate_level`, `broken_level` |
| 10 *(tùy chọn)* | `near_misses` / `near_misses_truncated` | `List[Dict]` / `int` | Chỉ xuất hiện khi `record_near_misses = True`; lưu tối đa `max_near_miss_records` bản ghi và số lượng bị cắt bớt |

*Bất biến phễu được đảm bảo:* `0 <= signals_total <= pullback_line_body_passed <= pullback_level_touches`.

### 7.2. Setup Audit Metadata (`Signal.metadata` $\rightarrow$ `TradeRecord.metadata`)
Mỗi `Signal` phát ra gắn kèm đầy đủ metadata và được `BacktestEngine` tự động sao chép sang `TradeRecord.metadata` (chỉ serialize key `"metadata"` trong `TradeRecord.to_dict()` khi không rỗng để bảo toàn tương thích ngược):
- `direction`: `"LONG"` | `"SHORT"`
- `pattern`: `"PINBAR"` | `"ENGULFING"` | `"PINBAR+ENGULFING"`
- `broken_level`: giá đường đỉnh/đáy bị phá
- `breakout_timestamp`: timestamp ISO-8601 UTC của nến phá vỡ
- `signal_timestamp`: timestamp ISO-8601 UTC của nến phát tín hiệu pullback
- `bars_since_breakout`: số nến từ lúc phá vỡ đến nến pullback *(thống kê phân phối thời gian pullback thực tế thay vì đoán cứng `N`)*
- `ema_matched`: `"EMA20"` | `"EMA50"` | `"BOTH"`
- `ema_20`, `ema_50`, `atr_14`: giá trị chỉ báo tại nến tín hiệu
- `candle_range`, `body_ratio`, `dominant_wick_ratio`, `risk_dist`, `rr_ratio`
- `sl_mode`: `"candle_extreme"` | `"full_candle_range"`
- `engulfing_touch_scope`: `"signal_bar"` | `"pattern_pair"`

### 7.3. Near-Miss Audit (`record_near_misses = False`)
Khi bật `record_near_misses = True`, chiến lược ghi danh sách tối đa `max_near_miss_records` *(mặc định `500`)* bản ghi các nến đã chạm `broken_level` nhưng bị loại ở bước Line-Body, Price Action hoặc Risk Guardrail, đồng thời đếm phần vượt trần vào `near_misses_truncated`:
- Các giá trị `reject_reason`: `"body_crossed_level"`, `"no_ema_touch"`, `"body_crossed_ema"`, `"no_pa_pattern"`, `"invalid_sl_tp"`.
- Schema mỗi phần tử trong `near_misses`: `timestamp`, `bar_index`, `direction`, `broken_level`, `bars_since_breakout`, `open`, `high`, `low`, `close`, `ema_20`, `ema_50`, `ema_matched`, `reject_reason`.

### 7.4. Hướng dẫn Chạy CLI & Đọc Signal Funnel / Audit Metadata
```powershell
# 1. Xác nhận chiến lược và aliases đã đăng ký
.\.venv\Scripts\python.exe main.py --list-strategies

# 2. Chạy backtest chuẩn (không sửa run.yaml, ghi kết quả vào results/)
.\.venv\Scripts\python.exe main.py --config run.yaml --strategy ema_pivot_pullback --symbol BTCUSD --timeframe 4h --warmup 215

# 3. Bật Near-Miss Audit và so sánh biến thể tham số phục vụ kiểm chứng thủ công (human verification)
.\.venv\Scripts\python.exe main.py --config run.yaml --strategy ema_pivot_pullback --symbol BTCUSD --timeframe 4h --warmup 215 `
  --set-param record_near_misses=true `
  --set-param max_near_miss_records=200 `
  --set-param engulfing_touch_scope=pattern_pair `
  --set-param sl_mode=full_candle_range
```

Sau khi chạy, CLI in ra đường dẫn `Saved summary: results/<run_dir>/<run_slug>_summary.json`. Đọc nhanh phễu lọc, metadata lệnh và danh sách near-miss bằng Python:
```powershell
.\.venv\Scripts\python.exe -c "
import json, glob
path = sorted(glob.glob('results/**/*_summary.json', recursive=True))[-1]
data = json.load(open(path, encoding='utf-8'))
diag = data['strategy_diagnostics']
print('File:', path)
print('Funnel:', {k: diag[k] for k in ['breakouts_triggered','pullback_level_touches','pullback_line_body_passed','signals_total','conversion_rates','near_miss_counts','bars_since_breakout_stats']})
print('Sample trades metadata:', [t.get('metadata') for t in data['trades'][:3]])
print('Sample near_misses:', diag.get('near_misses', [])[:3])
"
```
**Quy trình Human Verification khuyến nghị:**
1. Chạy lệnh có `--set-param record_near_misses=true` trên tài sản & khung thời gian nghiên cứu.
2. Mở TradingView kèm script Pine `"EMA & Trend Pro"`, đối chiếu từng lệnh trong `trades[].metadata` theo `breakout_timestamp`, `signal_timestamp`, `broken_level`, `ema_matched`, `pattern`.
3. Rà soát mẫu trong `strategy_diagnostics.near_misses` theo từng `reject_reason` (ưu tiên `body_crossed_level` và `no_ema_touch`) để quyết định có cần nới nhẹ `touch_tolerance_atr` hoặc bật `engulfing_touch_scope="pattern_pair"` cho nghiên cứu hay giữ nguyên đặc tả chặt.

---

## 8. Bảng Tham số Cấu hình (`default_params`)

> **Registry & Parameter Aliases:**
> - **Strategy Registry:** canonical name `"ema_pivot_pullback"`, aliases `"pivot_pullback"`, `"ema_pullback"` (`source="builtin"`).
> - **Parameter Aliases:** chấp nhận `enable_long` / `enable_short` tương đương `allow_long` / `allow_short`.

| Tham số | Kiểu | Mặc định | Mô tả |
|---|---|---|---|
| `ema_fast` | `int` | `10` | EMA nhanh xác định xu hướng |
| `ema_trend` | `int` | `89` | EMA chậm xác định xu hướng |
| `ema_pb_1` | `int` | `20` | Đường EMA pullback thứ nhất |
| `ema_pb_2` | `int` | `50` | Đường EMA pullback thứ hai |
| `ema_long_term` | `int` | `200` | EMA dài hạn tính sẵn trong `calculate_indicators()` (đồng bộ script Pine) |
| `atr_period` | `int` | `14` | Chu kỳ Wilder ATR |
| `pivot_left` | `int` | `5` | Số nến bên trái xác nhận pivot |
| `pivot_right` | `int` | `5` | Số nến bên phải xác nhận pivot (độ trễ nhân quả) |
| `pivot_strict_both_sides` | `bool` | `False` | `False`: `>` trái / `>=` phải (chuẩn chống flat-top TradingView); `True`: nghiêm ngặt 2 phía |
| `use_wick_break` | `bool` | `False` | `False`: phá theo `close`; `True`: phá theo `high/low` |
| `allow_long` | `bool` | `True` | Bật chiều Long *(alias: `enable_long`)* |
| `allow_short` | `bool` | `True` | Bật chiều Short *(alias: `enable_short`)* |
| `invalidation_mode` | `str` | `"ema50_and_level"` | `"ema50_and_level"` \| `"strict_level"` *(alias `"level_only"`)* \| `"ema20_ema50_cross"` \| `"trend_only"` |
| `max_pullback_bars` | `Optional[int]` | `None` | Giới hạn số nến chờ pullback (`None` = không giới hạn cứng) |
| `touch_tolerance_atr` | `float` | `0.0` | Dung sai chạm đường tính theo ATR (`0.0` = chạm đúng đường) |
| `enable_pinbar` | `bool` | `True` | Bật mẫu hình Pinbar |
| `enable_engulfing` | `bool` | `True` | Bật mẫu hình Engulfing |
| `engulfing_touch_scope` | `str` | `"signal_bar"` | `"signal_bar"` (chặt trên nến `t`) \| `"pattern_pair"` (râu cụm 2 nến) |
| `pinbar_min_wick_ratio` | `float` | `0.60` | Tỷ lệ râu chính tối thiểu / biên độ nến |
| `pinbar_max_body_ratio` | `float` | `0.30` | Tỷ lệ thân tối đa / biên độ nến |
| `pinbar_max_opp_wick_ratio` | `float` | `0.20` | Tỷ lệ râu đối diện tối đa / biên độ nến |
| `pinbar_wick_to_body_min` | `float` | `2.0` | Tỷ lệ tối thiểu râu chính / thân nến |
| `pinbar_require_directional_close` | `bool` | `False` | Bắt buộc Pinbar đóng đúng chiều xu hướng hay không |
| `engulfing_require_opposite_prev` | `bool` | `True` | Nến trước Engulfing phải ngược chiều |
| `engulfing_min_body_ratio` | `float` | `0.50` | Tỷ lệ thân tối thiểu / biên độ nến Engulfing |
| `sl_mode` | `str` | `"candle_extreme"` | `"candle_extreme"` \| `"full_candle_range"` |
| `sl_buffer_atr` | `float` | `0.0` | Đệm SL bổ sung theo ATR |
| `rr_ratio` | `float` | `3.5` | Tỷ lệ Risk:Reward cố định |
| `min_risk_atr` | `float` | `0.0` | Ngưỡng rủi ro tối thiểu theo ATR để lọc nến quá bé |
| `exit_on_trend_flip` | `bool` | `False` | Đóng lệnh sớm khi `EMA 10` cắt ngược `EMA 89` hay giữ đến SL/TP |
| `record_near_misses` | `bool` | `False` | Ghi lại danh sách near-miss để kiểm chứng thủ công |
| `max_near_miss_records` | `int` | `500` | Số lượng bản ghi `near_misses` tối đa lưu trong `strategy_diagnostics` |
| `restore_quota_on_reject` | `bool` | `False` | Nếu `True` và engine từ chối vì lý do khác `gap_protection` (VD `max_positions`), hoàn trạng thái `CONSUMED` $\rightarrow$ `WAITING_PULLBACK` |

---

## 9. Tích hợp Kiến trúc vào QuantSystem (Đã triển khai)

- **Pure Helpers:** `quantsystem/strategy/builtin/_ema_pivot_pullback_helpers.py` (`compute_ema`, `compute_wilder_atr`, `compute_causal_pivot_high`, `compute_causal_pivot_low`, `evaluate_line_body_constraint`, `detect_pinbar`, `detect_engulfing`, `compute_sl_tp`).
- **Strategy Core:** `quantsystem/strategy/builtin/ema_pivot_pullback.py` (`EmaPivotPullback(BaseStrategy)`), export tại `quantsystem/strategy/builtin/__init__.py` và đăng ký trong `quantsystem/strategy/registry.py` dưới canonical name `"ema_pivot_pullback"` (aliases: `"pivot_pullback"`, `"ema_pullback"`).
- **Domain Plumbing (tương thích ngược 100%):**
  - `TradeRecord.metadata` (`quantsystem/domain/entities/trade.py`) nhận bản sao từ `Signal.metadata`; chỉ serialize khi non-empty.
  - `BacktestResult.strategy_diagnostics` (`quantsystem/domain/services/backtest_result.py`) thu thập từ `strategy.get_diagnostics()` trong `BacktestEngine` (`quantsystem/domain/services/backtest_engine.py`); chỉ serialize khi non-empty.
- **CLI Output:** `_single_payload()` (`quantsystem/interfaces/cli/backtest_cli.py`) tự động bổ sung `"strategy_diagnostics"` vào `<run_slug>_summary.json` khi non-empty.
- **Warmup tối thiểu:** `warmup_bars >= max(ema_trend, ema_pb_2, ema_long_term) + pivot_left + pivot_right` (khuyến nghị `warmup_bars >= 215`). Khi chạy qua `BacktestEngine` có `warmup_bars > 0`, `generate_signals()` tự động replay nhân quả các nến tiền warmup (`record_diagnostics=False`) để đồng bộ `trend_state` & `candidate_level` mà không làm phình phễu đếm.

---

## 10. Tiêu chí Nghiệm thu (Acceptance Tests — Đã xác minh)

Bộ unit tests tại `tests/test_ema_pivot_pullback_strategy.py` (**21 unit tests mới** trên 6 nhóm; tổng toàn suite **`54/54 PASS`**, 0 regression):

1. **Zero Look-Ahead & Pivot Causality (`TestZeroLookAheadAndPivotCausality`, 3 tests):** Xác nhận `pivot(5, 5)` đúng tại `p + 5`, chống flat-top/flat-bottom, thay đổi OHLCV từ `t + 1` trở đi không làm thay đổi indicator, state hay `Signal` tại `<= t`.
2. **Pine Script Parity (`TestPineScriptParity`, 4 tests):** Khớp `trend_state`, reset khi `EMA 10` cắt `EMA 89`, `use_wick_break = False/True`, warmup replay parity và `StrategyRegistry` + aliases (`pivot_pullback`, `ema_pullback`, `enable_long`/`enable_short`).
3. **Structure Rollover & Invalidation (`TestStructureRolloverAndInvalidation`, 3 tests):** Pivot mới chưa phá không ghi đè `broken_level`; Rollover khi phá `candidate_level`; đủ 4 mode (`ema50_and_level`, `strict_level`/`level_only`, `ema20_ema50_cross`, `trend_only`) + `max_pullback_bars` + Trend Flip.
4. **Line-Body Constraint Boundaries (`TestLineBodyConstraintBoundaries`, 3 tests):** Kiểm chứng biên Long & Short (`EMA20`, `EMA50`, `BOTH`), toàn bộ `reject_reason`, `touch_tolerance`, `invalid_bar`, và đối chiếu `engulfing_touch_scope` (`"signal_bar"` vs `"pattern_pair"`).
5. **Price Action, SL/TP 3.5R & Engine Integration (`TestPriceActionSlTpAndEngineIntegration`, 5 tests):** Bullish/Bearish Pinbar & Engulfing, SL/TP 3.5R ở cả 2 `sl_mode`, guardrails (`range == 0` / `NaN` / `min_risk_atr`), `BacktestEngine` SL-before-TP, Gap Protection giữ `CONSUMED`, One-Shot và `on_signal_rejected`.
6. **Diagnostics Funnel, Metadata & CLI (`TestDiagnosticsFunnelMetadataAndCli`, 3 tests):** Bất biến phễu `0 <= signals_total <= pullback_line_body_passed <= pullback_level_touches`, `near_miss_counts`, `bars_since_breakout_stats`, `TradeRecord.metadata`, backward compatibility `to_dict()` và CLI `_single_payload()`.

---

## 11. Kết quả Thực nghiệm Baseline & Ghi chú Vận hành (Stage T — 2026-11-29)

*Thiết lập chạy thực nghiệm chỉ đọc trên kho `storage/candles/`: `execution_mode="next_bar_open"`, `enable_gap_protection=True`, `max_positions=1`, `risk_per_trade=1%`, `commission=0.05%`, `slippage=0.02%`, `warmup_bars=215`, `rr_ratio=3.5` (hòa vốn lý thuyết trước phí = `22.22%`).*

### 11.1. Tóm tắt Signal Funnel Baseline (Mặc định: `ema50_and_level`, `signal_bar`, `candle_extreme`)

| Tài sản / TF | Bars | Breakouts | Level Touches | Line-Body Passed | Signals (P / E) | Trades | Win Rate | PF | Return | Max DD | `bsb` Median |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `BTCUSD 1h` | 74,887 | 1,781 | 12,271 | 454 (3.7%) | 112 (98 / 14) | 111 | 18.9% | 0.73 | -27.2% | 31.0% | 11.0 |
| `BTCUSD 4h` | 18,575 | 451 | 2,808 | 132 (4.7%) | 33 (31 / 2) | 33 | 9.1% | 0.32 | -20.4% | 24.1% | 13.0 |
| `ETHUSD 4h` | 18,575 | 415 | 2,729 | 87 (3.2%) | 26 (25 / 1) | 25 | 16.0% | 0.63 | -8.8% | 15.4% | 11.5 |
| `BTCUSD 1d` | 3,986 | 100 | 659 | 6 (0.9%) | 0 (0 / 0) | 0 | 0.0% | 0.00 | +0.0% | 0.0% | — |
| `ETHUSD 1d` | 2,920 | 72 | 428 | 15 (3.5%) | 2 (2 / 0) | 2 | 0.0% | 0.00 | -2.0% | 2.0% | 12.0 |
| `SPY 1d` | 6,374 | 175 | 845 | 40 (4.7%) | 10 (9 / 1) | 8 | 25.0% | 1.19 | +0.7% | 3.4% | 12.5 |
| `GC_F 1d` | 6,193 | 153 | 628 | 15 (2.4%) | 2 (2 / 0) | 1 | 0.0% | 0.00 | -1.2% | 1.2% | 11.0 |
| `EURUSD_X 1d` | 5,567 | 138 | 645 | 58 (9.0%) | 35 (35 / 0) | 23 | 4.3% | 0.26 | -11.8% | 14.6% | 12.0 |

### 11.2. Kết luận Tham số & Khuyến nghị Nghiên cứu
1. **Giữ mặc định `invalidation_mode="ema50_and_level"` (`max_pullback_bars=None`):** Phân phối `bars_since_breakout` thực tế ổn định quanh **median 11–13 nến** (`p75 ≈ 15–18`). `strict_level` cắt mất 33–50% tín hiệu và làm giảm PF trên `ETHUSD 4h` (`0.63 -> 0.30`) lẫn `BTCUSD 1h` (`0.73 -> 0.57`), còn `trend_only` kéo dài setup tới 65 nến gây loãng cấu trúc.
2. **Giữ mặc định `engulfing_touch_scope="signal_bar"` và `sl_mode="candle_extreme"`:**
   - `"signal_bar"` trung thành tuyệt đối đặc tả 1 nến (dù khiến Engulfing rất chọn lọc); bật `"pattern_pair"` tăng tần suất Engulfing **2.4x–6x** khi cần khảo sát cụm 2 nến.
   - `"candle_extreme"` hoạt động tốt hơn trên `BTCUSD 1h` (`PF 0.73` vs `0.55`); có thể thử `"full_candle_range"` trên khung `4h` nhiều râu quét (`BTCUSD 4h` PF `0.32 -> 0.46`; `ETHUSD 4h` + `pattern_pair` PF `0.92`).
3. **Vai trò bộ lọc + Human Verification:** `body_crossed_level` chiếm **79%–87%** tổng số lần chạm mức, còn chạy máy 100% ở R:R = 3.5 không buffer/tolerance cho WR dưới mức hòa vốn `22.22%` trên phần lớn Crypto/FX (trừ `SPY 1d`: WR `25.0%`, PF `1.19`). Bật `record_near_misses=True` kết hợp `trades[].metadata` là bước kiểm chứng bắt buộc trước khi tinh chỉnh thêm.

### 11.3. Backlog Polish Nhỏ (Không chặn Release)
1. Bổ sung kiểm tra `math.isfinite` cho các tham số float đầu vào tại `quantsystem/strategy/builtin/ema_pivot_pullback.py:224-231` để phòng trường hợp người dùng truyền `NaN`/`inf` trực tiếp qua `params`.
2. Dọn thuộc tính nội bộ `_candidate_confirm_idx` hiện chưa sử dụng trong `EmaPivotPullback`.
