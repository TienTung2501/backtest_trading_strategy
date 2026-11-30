# SPEC: Chế Độ Báo Cáo Theo Kỳ (Theo Tháng / Theo Quý) & Tổng Hợp Cuối Kỳ

> **Trạng thái:** Implemented (2026-11-30) — Đã triển khai hoàn chỉnh và nghiệm thu `80/80` unit tests + `6/6` real-data CLI smoke tests PASS
> **Phạm vi:** `domain/services/reporting.py`, `domain/services/backtest_engine.py`, `application/use_cases/run_portfolio_backtest.py`, `reporting/`, `config/runtime.py`, `interfaces/cli/report_formatter.py`, `interfaces/cli/backtest_cli.py`
> **Chế độ thực thi áp dụng:** `single`, `portfolio`, `paper` *(không áp dụng cho `live` vì chỉ là 1 decision cycle tại `as_of`)*

---

## 1. Bối Cảnh & Phân Tích Hiện Trạng Hệ Thống

### 1.1. Hiện trạng luồng Report trong QuantSystem
Hiện tại, khi chạy backtest (`single`, `portfolio`, `paper`), kết quả được xuất qua 4 kênh nhưng **tất cả đều lấy toàn bộ thời gian chạy (`full`) làm trung tâm hiển thị**:

1. **Terminal / CLI (`quantsystem/interfaces/cli/backtest_cli.py`)**:
   - Chỉ in duy nhất 1 khối JSON `result.summary()` đại diện cho toàn bộ thời gian backtest. Không hiển thị tiến trình từng tháng hoặc từng quý.
2. **Domain Periodic Summary (`quantsystem/domain/services/reporting.py` — `build_periodic_summary`)**:
   - Chỉ hỗ trợ `M` (tháng) và `Y` (năm). **Chưa hỗ trợ Quý (`Q`)**: mọi chuỗi `frequency` không bắt đầu bằng `"M"` đều rơi vào nhánh `"year"`.
   - Bộ chỉ số mỗi kỳ còn thiếu nhiều chỉ tiêu quan trọng (`profit_factor`, `sharpe_ratio`, `gross_profit`, `gross_loss`, `commission`, `equity_change`, `cumulative_return`, `global_max_drawdown`, `opened_trades`, `carried_open_trades`, `bars_count`, `is_partial`).
3. **Markdown Investment Memo (`_build_backtest_readme`)**:
   - Hiển thị bảng KPI toàn thời gian trước, rồi chỉ tóm tắt 4 dòng `Best/Worst month` và `Best/Worst year` — chưa có bảng chi tiết từng kỳ theo trình tự thời gian rồi tổng hợp lại ở cuối.
4. **Biểu đồ (`quantsystem/reporting/visualization.py`)**:
   - Panel `[1, 0]` của `*_dashboard.<fmt>` hardcode `_monthly_returns(eq)` — không chuyển sang Quarterly khi chạy chế độ theo quý.

### 1.2. Các Lỗ Hổng Toán Tài Chính Cần Xử Lý Trong Hiện Trạng
Qua rà soát mã nguồn đối chiếu với chuẩn `quant-numerical-and-financial-integrity`, phát hiện **5 điểm sai lệch toán học** cần sửa triệt để khi xây dựng tính năng này:

| # | Vị trí hiện tại | Vấn đề | Hậu quả |
|---|---|---|---|
| 1 | `reporting.py` (`build_periodic_summary`, dòng 111–122) | Lấy `start_eq = period_first` (equity cuối bar đầu tiên của kỳ) thay vì equity kết thúc kỳ trước (`prev_end_equity` / `initial_capital`) | Bỏ sót lợi nhuận từ bar cuối kỳ $k-1$ đến bar đầu kỳ $k$; **tích lũy lợi nhuận các kỳ không khớp `total_return` tổng** ($\prod (1+R_k) \ne E_{\text{end}}/E_{\text{start}}$). |
| 2 | `visualization.py` (`_monthly_returns`, dòng 242) | Dùng `eq.resample("ME").last().pct_change().dropna()` | **Mất hoàn toàn kỳ đầu tiên** trên biểu đồ lợi nhuận định kỳ. |
| 3 | `reporting.py` (dòng 130–134) | Tính `period_dd` chỉ trên `eq_slice` mà không neo mốc mở kỳ `start_eq` | Nếu bar đầu tiên của tháng/quý giảm mạnh so với cuối kỳ trước, drawdown nội kỳ bị đánh giá thấp hơn thực tế. |
| 4 | `reporting.py` (dòng 136–141) | So sánh trực tiếp `t.exit_time.year/month` mà chưa ép chuẩn UTC đồng bộ với `equity_curve.index` | Nguy cơ lệch kỳ ở ranh giới cuối tháng/cuối quý nếu có chênh lệch timezone. |
| 5 | `reporting.py` & `performance_metrics.py` | `profit_factor` có thể trả về `float("inf")`; `compute_metrics` trả về `_empty_metrics` (return = 0) khi 0 lệnh đóng | `Infinity` không hợp lệ trong JSON chuẩn; một tháng/quý không đóng lệnh nhưng đang giữ vị thế mở (mark-to-market thay đổi) vẫn phải phản ánh đúng `period_return` và `max_drawdown`. |

---

## 2. Mục Tiêu & Các Quyết Định Thiết Kế Đã Chốt

### 2.1. Mục tiêu nghiệp vụ (đã xác nhận)
1. **Luôn luôn có kết quả tổng hợp toàn bộ (`Full Backtest Consolidated Summary`) ở cuối cùng** trong mọi chế độ báo cáo.
2. **2 chế độ chi tiết theo kỳ chính**:
   - **`monthly` (Theo tháng — Mặc định mới):** Hiển thị lần lượt từng tháng (`YYYY-MM`) theo đúng thứ tự thời gian $\rightarrow$ **cuối cùng tổng hợp hiển thị kết quả toàn bộ backtest**.
   - **`quarterly` (Theo quý):** Hiển thị lần lượt từng quý (`YYYY-Q1`, `YYYY-Q2`, `YYYY-Q3`, `YYYY-Q4`) theo đúng thứ tự thời gian $\rightarrow$ **cuối cùng tổng hợp hiển thị kết quả toàn bộ backtest**.
   - **`full` (Tùy chọn rút gọn):** Nếu người dùng chủ động truyền `--report-period full` hoặc đặt `period_mode: full` trong YAML, chỉ hiển thị phần tổng toàn bộ (tương thích hoàn toàn với chế độ gọn cũ).
3. **Chế độ `portfolio` áp dụng thiết kế 2 tầng (Phương án B):**
   - **Trên Terminal (`stdout`) và `README.md`:** Hiển thị **Mức 1 (Portfolio-level)** — mỗi tháng/quý là 1 dòng đại diện toàn danh mục để bảng luôn gọn, sạch, dễ đọc kể cả với backtest 20 năm $\rightarrow$ cuối cùng tổng hợp toàn bộ danh mục.
   - **Trong JSON (`*_summary.json`) và CSV riêng (`*_periods_<mode>_legs.csv`):** Lưu thêm **Mức 2 (Per-Leg Attribution per Period)** — đóng góp lợi nhuận và chỉ số giao dịch của từng leg trong từng tháng/quý để phân tích sâu.
4. **Biểu đồ gọn nhẹ:** Chỉ tự động chuyển đổi panel lợi nhuận định kỳ (`axes[1, 0]`) trong `*_dashboard.<fmt>` giữa **Monthly Returns (%)** và **Quarterly Returns (%)** theo chế độ đang chạy (kèm sửa lỗi mất kỳ đầu tiên); **không** sinh thêm heatmap hay hàng loạt ảnh riêng từng kỳ.

### 2.2. Lựa chọn Kiến trúc Mô phỏng: Continuous Attribution vs. Reset-per-Period

| Tiêu chí | Phương án A: Continuous Backtest + Periodic Attribution *(Chọn)* | Phương án B: Reset vốn & cắt lệnh mỗi kỳ *(Loại)* |
|---|---|---|
| Cơ chế chạy engine | Engine chạy **liên tục** trên toàn `[start, end]`, compounding thực tế, vị thế giữ tự nhiên qua ranh giới kỳ | Reset về `initial_capital` và ép đóng vị thế cuối mỗi tháng/quý |
| Tính thực tế giao dịch | Đúng bản chất live trading (đặc biệt với Trend Following / Swing giữ lệnh nhiều tuần–tháng) | Giả tạo, bẻ gãy logic chiến lược và phát sinh chi phí đóng/mở ảo |
| Chi phí warmup | Chạy warmup 1 lần duy nhất | Mất warmup lặp lại ở mọi kỳ hoặc phải tải thừa dữ liệu |
| Khả năng tổng hợp cuối kỳ | **Khớp 100% toán học** giữa từng kỳ và kết quả full backtest | Không thể tổng hợp thành kết quả full backtest |

**Quyết định thiết kế:** Áp dụng **Phương án A (Continuous Backtest + Mark-to-Market Periodic Attribution)**. `BacktestEngine` không bị sửa logic khớp lệnh; toàn bộ việc phân kỳ, tính toán chỉ số từng kỳ và tổng hợp đối soát diễn ra ở tầng Domain Service + Reporting + CLI.

---

## 3. Đặc Tả Toán Tài Chính & Quy Tắc Phân Kỳ

### 3.1. Chuẩn hóa Thời gian & Định nghĩa Kỳ (UTC Bucketing)
Mọi timestamp trong `equity_curve.index`, `trade.entry_time`, `trade.exit_time` được chuẩn hóa về **UTC** trước khi gom nhóm:

- **Chế độ `monthly`**: Khóa kỳ `period_key = "YYYY-MM"` (ví dụ `"2024-01"`, `"2024-02"`).
- **Chế độ `quarterly`**:
  - Tháng 1–3 $\rightarrow$ `Q1` (`"YYYY-Q1"`)
  - Tháng 4–6 $\rightarrow$ `Q2` (`"YYYY-Q2"`)
  - Tháng 7–9 $\rightarrow$ `Q3` (`"YYYY-Q3"`)
  - Tháng 10–12 $\rightarrow$ `Q4` (`"YYYY-Q4"`)
- **Chỉ tạo kỳ có dữ liệu thực tế** xuất hiện trong `equity_curve` (sắp xếp tăng dần theo thời gian). Nếu kỳ đầu hoặc kỳ cuối không bao phủ đủ lịch tháng/quý (ví dụ bắt đầu `2024-01-15` hoặc kết thúc `2024-03-10`), gắn cờ `is_partial: true`.

### 3.2. Kế toán Đường vốn Liên kỳ (Boundary Carry-Over)
Gọi danh sách các kỳ có dữ liệu là $k = 1, 2, \dots, K$, với tập điểm đường vốn *mark-to-market* trong kỳ $k$ là $E^{(k)} = [e_{k,1}, e_{k,2}, \dots, e_{k,m_k}]$:

- **Vốn đầu kỳ ($E_{\text{start}, k}$):**
  - Kỳ đầu tiên ($k = 1$): $E_{\text{start}, 1} = \text{initial\_capital}$ *(nếu `initial_capital > 0`, ngược lại lấy $e_{1,1}$)*.
  - Kỳ tiếp theo ($k > 1$): $E_{\text{start}, k} = E_{\text{end}, k-1}$ (bằng chính xác vốn cuối kỳ liền trước).
- **Vốn cuối kỳ ($E_{\text{end}, k}$):** $E_{\text{end}, k} = e_{k, m_k}$.
- **Biến động vốn trong kỳ (Mark-to-Market Equity Delta):**
  $$\Delta E_k = E_{\text{end}, k} - E_{\text{start}, k}$$
- **Lợi nhuận kỳ (Simple Return):**
  $$R_k = \begin{cases} \dfrac{E_{\text{end}, k} - E_{\text{start}, k}}{E_{\text{start}, k}} & \text{nếu } E_{\text{start}, k} > 0 \\ 0.0 & \text{nếu } E_{\text{start}, k} \le 0 \text{ (trạng thái phá sản)} \end{cases}$$
- **Lợi nhuận lũy kế đến cuối kỳ $k$:**
  $$R_{\text{cum}, k} = \frac{E_{\text{end}, k}}{E_{\text{initial}}} - 1$$

### 3.3. Drawdown Mark-to-Market trong Kỳ
Mỗi kỳ tính **2 chỉ số drawdown** từ đường vốn *mark-to-market* (đã bao gồm *unrealized PnL*):

1. **`period_max_drawdown`** *(Intra-period DD, âm hoặc 0.0)*:
   - Xây chuỗi neo mở kỳ: $\tilde{E}^{(k)} = [E_{\text{start}, k}, e_{k,1}, \dots, e_{k,m_k}]$.
   - Đỉnh cục bộ chạy trong kỳ: $P^{(k)}_i = \max_{0 \le j \le i} \tilde{E}^{(k)}_j$.
   - $\text{period\_max\_drawdown}_k = \min_i \left(\dfrac{\tilde{E}^{(k)}_i - P^{(k)}_i}{P^{(k)}_i}\right)$ (bảo vệ khi $P^{(k)}_i \le 0$).
2. **`global_max_drawdown`** *(All-time-high DD đạt được trong kỳ $k$, âm hoặc 0.0)*:
   - Giá trị nhỏ nhất trong kỳ $k$ của chuỗi `drawdown_curve` toàn cục (tính từ đỉnh cao nhất lịch sử tính từ đầu backtest đến thời điểm hiện tại).
   - Bất biến: $\min_{k=1..K} \text{global\_max\_drawdown}_k = \text{max\_drawdown}_{\text{full}}$.

### 3.4. Quy tắc Gán Lệnh & Xử lý Lệnh Vắt Qua Ranh Giới Kỳ (Cross-Boundary Trades)
- **`total_trades` (Closed Trades in Period):** Tập lệnh có `is_closed == True` và `exit_time` (UTC) thuộc kỳ $k$. Mọi chỉ số giao dịch (`winning_trades`, `losing_trades`, `win_rate`, `realized_pnl`, `gross_profit`, `gross_loss`, `profit_factor`, `expectancy`, `avg_r_multiple`, `commission`) tính trên tập lệnh này.
- **`opened_trades`:** Số lệnh có `entry_time` (UTC) thuộc kỳ $k$.
- **`carried_open_trades`:** Số lệnh đang mở tại thời điểm kết thúc kỳ $k$ (`entry_time <= period_end_ts` và (`exit_time is None` hoặc `exit_time > period_end_ts`)).
- **`unrealized_pnl_delta` (suy dẫn):** $\Delta E_k - \text{realized\_pnl}_k$ *(với portfolio có phí rebalance, phản ánh $\Delta \text{Unrealized PnL} - \text{Rebalance Costs}$ trong kỳ)*.

### 3.5. Phân bổ Đóng góp Từng Leg Theo Kỳ Cho Chế Độ Portfolio (Mức 2)
Trong `RunPortfolioBacktestUseCase` (`_combine_equity_curves`), tại mỗi bar $t$ thuộc kỳ $k$, hệ thống đã tính trực tiếp trọng số thực tế sau trôi (*pre-bar drifted weight*) $w_{i, t}$, lợi nhuận bar $r_{i, t}$ của từng leg $i \in \{1, \dots, L\}$, và chi phí rebalance tại bar $t$:

- **Đóng góp PnL bằng tiền của leg $i$ trong kỳ $k$ (Chính xác từng bar):**
  $$\text{portfolio\_pnl\_contribution}_{i, k} = \sum_{t \in k} E_{t-1}^{\text{after\_rebal}} \cdot w_{i, t} \cdot r_{i, t}$$
- **Đóng góp lợi nhuận (%) của leg $i$ vào danh mục trong kỳ $k$:**
  $$\text{portfolio\_return\_contribution}_{i, k} = \begin{cases} \dfrac{\text{portfolio\_pnl\_contribution}_{i, k}}{E_{\text{start}, k}} & \text{nếu } E_{\text{start}, k} > 0 \\ 0.0 & \text{ngược lại} \end{cases}$$
- **Chi phí Rebalance của danh mục trong kỳ $k$:**
  $$\text{rebalance\_cost}_{k} = \sum_{t \in k} \left(E_{t-1}^{\text{before\_rebal}} - E_{t-1}^{\text{after\_rebal}}\right)$$
- **Đồng nhất thức cộng gộp tuyệt đối theo từng kỳ (Level 2 Reconciliation):**
  $$\sum_{i=1}^{L} \text{portfolio\_pnl\_contribution}_{i, k} - \text{rebalance\_cost}_{k} = \Delta E_k$$
  $$\sum_{i=1}^{L} \text{portfolio\_return\_contribution}_{i, k} - \frac{\text{rebalance\_cost}_{k}}{E_{\text{start}, k}} = R_k$$
- **Chế độ dự phòng (Fallback):** Nếu `PortfolioInstitutionalStandardReport` được gọi trực tiếp trong test/plugin mà không có chuỗi bar-level contributions từ `RunPortfolioBacktestUseCase`, hệ thống tự động suy diễn `portfolio_return_contribution = target_weight * leg_period_return` và gắn nhãn `attribution_method: "target_weight_estimate"` (thay vì `"exact_drifted_weight"`).

### 3.6. Sharpe & Ngoại lệ Số học ở Kỳ Ngắn
- **Chuỗi lợi nhuận cho Sharpe kỳ:** Tính trên $\tilde{E}^{(k)} = [E_{\text{start}, k}, e_{k,1}, \dots, e_{k,m_k}]$ để bao gồm luôn return bar đầu kỳ.
- **Bảo vệ mẫu nhỏ (`min_bars_for_period_sharpe`, mặc định `5`):**
  - Nếu số mẫu return trong kỳ `< min_bars_for_period_sharpe` hoặc `std == 0` hoặc `E_start <= 0` $\rightarrow$ trả về `sharpe_ratio: None` (hiển thị `n/a` trên bảng CLI/Markdown).
- **Hệ số năm hóa (`periods_per_year`):** Kế thừa `infer_periods_per_year(timeframe, equity_curve)` nhất quán với toàn hệ thống.
- **`profit_factor` an toàn JSON:**
  - `gross_loss > 0`: `gross_profit / gross_loss`.
  - `gross_loss == 0` và `gross_profit > 0`: `profit_factor = None`, `profit_factor_infinite = True` (hiển thị `"INF"` trên bảng CLI/Markdown; không sinh token `Infinity` trong JSON).
  - `gross_loss == 0` và `gross_profit == 0`: `0.0`.

### 3.7. Các Bất Biến Đối Soát Tự Động (`ReconciliationReport`)
Cuối báo cáo (ngay dưới khối `Full Backtest Summary`), hệ thống tự động xác thực:

1. **Compounding Return Reconciliation:** $\left| \prod_{k=1}^{K} (1 + R_k) - (1 + R_{\text{full}}) \right| \le 10^{-6}$ *(khi không phá sản)*
2. **Equity Conservation:** $\left| \left(E_{\text{initial}} + \sum_{k=1}^{K} \Delta E_k\right) - E_{\text{final}} \right| \le 10^{-6}$
3. **Closed Trades & Realized PnL Conservation:**
   $$\sum_{k=1}^{K} N_{\text{closed}, k} + N_{\text{unattributed}} = N_{\text{closed, full}}, \quad \left|\left(\sum_{k=1}^{K} \text{RealizedPnL}_k + \text{RealizedPnL}_{\text{unattributed}}\right) - \text{RealizedPnL}_{\text{full}}\right| \le 10^{-6}$$
4. **Global Drawdown Identity:** $\left|\min_{k=1..K} (\text{global\_max\_drawdown}_k) - \text{max\_drawdown}_{\text{full}}\right| \le 10^{-6}$
5. **Portfolio Leg Attribution Conservation *(chỉ khi `mode == "portfolio"` và `attribution_method == "exact_drifted_weight"`)*:**
   $$\max_{k=1..K} \left|\left(\sum_{i=1}^{L} \text{portfolio\_pnl\_contribution}_{i, k} - \text{rebalance\_cost}_{k}\right) - \Delta E_k\right| \le 10^{-6}$$

---

## 4. Đặc Tả Kiến Trúc & Hợp Đồng Dữ Liệu (Clean Architecture)

Thiết kế tuân thủ chặt ranh giới tầng: `interfaces -> application -> domain` và `reporting -> domain` (không đảo chiều phụ thuộc, giữ nguyên kiến trúc 1 tầng của `quantsystem/reporting/`).

```mermaid
flowchart LR
    CLI["CLI / YAML Config<br/>(--report-period monthly|quarterly|full)"] --> RT["RuntimeConfig<br/>ReportConfig.period_mode='monthly'"]
    RT --> UC["UseCase<br/>(Single / Portfolio + Leg Bar Contrib / Paper)"]
    UC --> RPT["Reporting Layer<br/>StrategyRunStandard / PortfolioInstitutional"]
    RPT --> DOM["Domain Service<br/>build_periodic_breakdown()<br/>build_portfolio_leg_periodic_breakdown()"]
    DOM --> RPT
    RPT --> STDOUT["Terminal Output<br/>(Mức 1: Kỳ -> Full Summary)"]
    RPT --> MD["README.md<br/>(Mức 1: Kỳ -> Full Summary)"]
    RPT --> JSON["*_summary.json<br/>(Mức 1 + Mức 2 leg_periods nếu portfolio)"]
    RPT --> CSV["*_periods_<mode>.csv<br/>+ *_periods_<mode>_legs.csv (portfolio)"]
    RPT --> VIZ["visualization.py<br/>(Dashboard Panel: Monthly / Quarterly)"]
```

### 4.1. Cấu hình YAML & CLI Interface

#### A. YAML Configuration (`run.yaml` / `run_portfolio_*.yaml`)
Bổ sung `period_mode` trong `reporting` (ưu tiên giải quyết: CLI flag `--report-period` > `reporting.params.period_mode` > `reporting.period_mode` > mặc định `"monthly"`):

```yaml
reporting:
  plugin_dirs:
    - report_plugins
  report: strategy_run_standard
  period_mode: monthly          # "monthly" (mặc định) | "quarterly" | "full"
  params:
    period_display_style: table # "table" (bảng gọn) | "detailed" (block chi tiết từng kỳ)
    save_periodic_csv: true     # xuất *_periods_<mode>.csv (+ *_periods_<mode>_legs.csv ở portfolio)
    min_bars_for_period_sharpe: 5
    include_yearly: true
    execution_quality_include_trade_rows: false
```

- **Chuẩn hóa alias đầu vào** (case-insensitive):
  - `"monthly"`, `"month"`, `"m"` $\rightarrow$ `"monthly"`
  - `"quarterly"`, `"quarter"`, `"q"` $\rightarrow$ `"quarterly"`
  - `"full"`, `"all"`, `"none"` $\rightarrow$ `"full"`
  - Giá trị khác $\rightarrow$ raise `ValueError` ngay khi load config / parse CLI (fail-fast).

#### B. CLI Flags (`quantsystem/interfaces/cli/backtest_cli.py`)
Bổ sung 2 flag mới:
- `--report-period {monthly,quarterly,full}`: Chọn chế độ báo cáo (`monthly` mặc định $\rightarrow$ chi tiết tháng + Full; `quarterly` $\rightarrow$ chi tiết quý + Full; `full` $\rightarrow$ chỉ in phần tổng).
- `--report-style {table,detailed}`: Chọn kiểu in từng kỳ trên terminal (`table` mặc định gọn gàng; `detailed` in chi tiết từng block kỳ nối tiếp nhau).

Ví dụ sử dụng:
```powershell
# Mặc định (monthly): hiển thị từng tháng -> cuối cùng tổng hợp toàn bộ
python main.py --config run.yaml

# Chế độ theo quý: hiển thị từng quý (Q1..Q4) -> cuối cùng tổng hợp toàn bộ
python main.py --config run.yaml --report-period quarterly

# Portfolio theo quý: Terminal/README hiện Mức 1 (toàn danh mục), JSON/CSV lưu thêm Mức 2 (từng leg)
python main.py --config run_portfolio_trendfollowing_research.yaml --mode portfolio --report-period quarterly

# Chế độ chỉ xem tổng như cũ (nếu cần chạy nhanh gọn)
python main.py --config run.yaml --report-period full
```

### 4.2. Hợp đồng Tầng Domain & Application

#### A. `quantsystem/domain/services/reporting.py`
1. `build_periodic_breakdown(...) -> Dict[str, Any]`:
   - Tạo cấu trúc `periodic_report` chuẩn cho cả `"M"` (`monthly`) và `"Q"` (`quarterly`) kèm `periods`, `period_aggregates`, `full_summary`, `reconciliation`.
2. `build_portfolio_leg_periodic_breakdown(...) -> Dict[str, Any]`:
   - Tính bảng Mức 2 (`leg_periods`) theo cùng khung kỳ `M` hoặc `Q` từ danh sách `PortfolioLegResult` và dữ liệu bar-level contributions (`exact_drifted_weight`, có fallback `target_weight_estimate`).
3. Giữ `build_periodic_summary(...)` tương thích ngược (nâng cấp hỗ trợ `"Q"` và sửa lỗi `start_eq` carry-over).

#### B. `quantsystem/application/use_cases/run_portfolio_backtest.py`
- Mở rộng `PortfolioRunResponse` thêm trường tùy chọn `attribution_data: Dict[str, Any] = field(default_factory=dict)` chứa:
  - `leg_bar_pnl_contributions`: `pd.DataFrame` (index = `combined_index`, columns = `leg_id`, giá trị = $\Delta E_{i, t}$).
  - `leg_bar_weights`: `pd.DataFrame` (index = `combined_index`, columns = `leg_id`, giá trị = $w_{i, t}$).
  - `bar_rebalance_costs`: `pd.Series` (index = `combined_index`, giá trị = chi phí rebalance bằng tiền tại bar $t$).
- `backtest_cli.py` truyền `portfolio_leg_results` và `portfolio_attribution_data` vào `ReportContext.extras` khi gọi `build_reports(..., mode="portfolio")`.

#### C. Schema `reports["periodic_report"]` trong `*_summary.json`
```json
{
  "mode": "quarterly",
  "frequency": "Q",
  "period_count": 4,
  "periods": [
    {
      "period": "2024-Q1",
      "period_start": "2024-01-01T00:00:00+00:00",
      "period_end": "2024-03-31T00:00:00+00:00",
      "bars_count": 91,
      "is_partial": false,
      "start_equity": 100000.0,
      "end_equity": 108500.0,
      "equity_change": 8500.0,
      "period_return": 0.085,
      "cumulative_return": 0.085,
      "period_max_drawdown": -0.042,
      "global_max_drawdown": -0.042,
      "sharpe_ratio": 1.85,
      "total_trades": 6,
      "opened_trades": 7,
      "carried_open_trades": 1,
      "winning_trades": 4,
      "losing_trades": 2,
      "win_rate": 0.6667,
      "realized_pnl": 7900.0,
      "unrealized_pnl_delta": 600.0,
      "gross_profit": 10200.0,
      "gross_loss": 2300.0,
      "profit_factor": 4.4348,
      "profit_factor_infinite": false,
      "expectancy": 1316.67,
      "avg_r_multiple": 0.92,
      "commission": 185.4,
      "rebalance_cost": 42.5
    }
  ],
  "period_aggregates": {
    "positive_periods": 3,
    "negative_periods": 1,
    "flat_periods": 0,
    "positive_period_rate": 0.75,
    "avg_period_return": 0.0521,
    "median_period_return": 0.0610,
    "std_period_return": 0.0485,
    "best_period": { "period": "2024-Q1", "period_return": 0.085 },
    "worst_period": { "period": "2024-Q3", "period_return": -0.021 },
    "max_consecutive_winning_periods": 2,
    "max_consecutive_losing_periods": 1
  },
  "leg_attribution_method": "exact_drifted_weight",
  "leg_periods": [
    {
      "period": "2024-Q1",
      "leg_id": "leg_gld",
      "symbol": "GLD",
      "strategy": "trend_following",
      "timeframe": "1d",
      "asset_class": "commodity",
      "target_weight": 0.22,
      "avg_effective_weight": 0.224,
      "leg_start_equity": 22000.0,
      "leg_end_equity": 25190.0,
      "leg_period_return": 0.145,
      "leg_period_max_drawdown": -0.031,
      "leg_total_trades": 3,
      "leg_winning_trades": 2,
      "leg_losing_trades": 1,
      "leg_win_rate": 0.6667,
      "leg_realized_pnl": 2840.0,
      "portfolio_pnl_contribution": 3210.0,
      "portfolio_return_contribution": 0.0321
    }
  ],
  "full_summary": {
    "start": "2024-01-01T00:00:00+00:00",
    "end": "2024-12-31T00:00:00+00:00",
    "initial_capital": 100000.0,
    "final_capital": 122140.0,
    "equity_change": 22140.0,
    "total_return": 0.2214,
    "cagr": 0.2214,
    "max_drawdown": -0.091,
    "sharpe_ratio": 1.42,
    "sortino_ratio": 2.11,
    "calmar_ratio": 2.43,
    "total_trades": 24,
    "winning_trades": 14,
    "losing_trades": 10,
    "win_rate": 0.5833,
    "total_pnl": 22140.0,
    "profit_factor": 1.94,
    "expectancy": 922.5,
    "avg_r_multiple": 0.64
  },
  "reconciliation": {
    "passed": true,
    "compounded_return_from_periods": 0.2214,
    "full_total_return": 0.2214,
    "return_diff": 0.0,
    "sum_equity_changes": 22140.0,
    "full_equity_change": 22140.0,
    "sum_period_closed_trades": 24,
    "full_closed_trades": 24,
    "unattributed_trades": 0,
    "min_global_drawdown_from_periods": -0.091,
    "full_max_drawdown": -0.091,
    "leg_attribution_reconciled": true,
    "max_leg_attribution_pnl_diff": 0.0
  }
}
```
*(Ghi chú: Với chế độ `single` và `paper`, các trường `leg_attribution_method`, `leg_periods`, `rebalance_cost` được bỏ qua — không xuất hiện.)*

### 4.3. Tương thích Ngược với Báo cáo Hiện có
- Trong `StrategyRunStandardReport` và `PortfolioInstitutionalStandardReport`:
  - Giữ nguyên **100%** các key hiện có (`overview`, `signal_timeline`, `trade_details`, `symbol_summary`, `monthly`, `yearly`, `execution_quality`, `portfolio_construction`, `portfolio_legs`, `portfolio_risk_review`) cùng `summary` và `metrics` ở root của `*_summary.json`.
  - Khi `period_mode in {"monthly", "quarterly"}`: bổ sung `periodic_report` (và bổ sung thêm key `quarterly` khi `period_mode == "quarterly"`).
  - Không làm vỡ bất kỳ unit test hoặc report plugin hiện có nào.

---

## 5. Đặc Tả Hiển Thị Trên Các Kênh Đầu Ra

Nguyên tắc nhất quán: **hiển thị lần lượt từng kỳ (Tháng hoặc Quý) trước $\rightarrow$ cuối cùng luôn hiển thị khối Tổng hợp Toàn bộ Backtest (`Full Backtest Consolidated Summary`)**.

### 5.1. Kênh 1 — Terminal Output (`stdout`) *(Mức 1 — gọn và đồng nhất cho cả `single`, `portfolio`, `paper`)*

#### Kiểu bảng (`period_display_style: "table"` — Mặc định):
```text
================================================================================
QUANT SYSTEM BACKTEST REPORT | MODE: QUARTERLY (Q)
Strategy: trend_rider | Symbol: BTCUSD | Timeframe: 1d
Range: 2024-01-01 -> 2024-12-31 | Initial Capital: $100,000.00
================================================================================

--- PERIOD-BY-PERIOD RESULTS (QUARTERLY) ---
Period   | Start Eq    | End Eq      | Ret %   | Cum %   | Per DD  | Glb DD  | Trades (Open) | Win%  | PF   | Realized PnL | Sharpe
---------+-------------+-------------+---------+---------+---------+---------+---------------+-------+------+--------------+-------
2024-Q1  | $100,000.00 | $108,500.00 |  +8.50% |  +8.50% |  -4.20% |  -4.20% |  6 (1)        | 66.7% | 4.43 |   +$7,900.00 |   1.85
2024-Q2  | $108,500.00 | $115,200.00 |  +6.18% | +15.20% |  -3.10% |  -3.10% |  7 (0)        | 57.1% | 2.15 |   +$7,300.00 |   1.54
2024-Q3  | $115,200.00 | $112,780.00 |  -2.10% | +12.78% |  -6.80% |  -6.80% |  5 (2)        | 40.0% | 0.78 |   -$3,100.00 |  -0.42
2024-Q4  | $112,780.00 | $122,140.00 |  +8.30% | +22.14% |  -2.95% |  -9.10% |  6 (0)        | 66.7% | 2.40 |  +$10,040.00 |   1.79

--- PERIOD DISTRIBUTION ---
Periods: 4 | Positive: 3 (75.0%) | Negative: 1 (25.0%) | Best: 2024-Q1 (+8.50%) | Worst: 2024-Q3 (-2.10%)
Avg Return: +5.22% | Median Return: +7.24% | Max Win Streak: 2 | Max Loss Streak: 1

================================================================================
FULL BACKTEST CONSOLIDATED SUMMARY (2024-01-01 -> 2024-12-31)
================================================================================
Final Capital : $122,140.00    | Total Return  : +22.14%    | CAGR          : +22.14%
Max Drawdown  : -9.10%         | Sharpe Ratio  : 1.42       | Sortino Ratio : 2.11
Calmar Ratio  : 2.43           | Profit Factor : 1.94       | Win Rate      : 58.3%
Total Trades  : 24 (14W / 10L) | Expectancy    : $922.50    | Avg R-Mult    : 0.64R
Reconciliation: PASS (Compounded +22.14% == Full +22.14% | Trades 24 == 24)
================================================================================
```
*(Dùng `tabulate` có sẵn trong `requirements.txt`, có fallback định dạng ASCII thuần nếu thiếu.)*

#### Kiểu chi tiết (`period_display_style: "detailed"`):
- In lần lượt từng block cho mỗi tháng/quý (hiển thị thêm `bars_count`, `is_partial`, `opened_trades`, `carried_open_trades`, `gross_profit`, `gross_loss`, `unrealized_pnl_delta`, `commission`), rồi chốt bằng khối **FULL BACKTEST CONSOLIDATED SUMMARY** ở cuối cùng.
- Với `period_mode == "full"`: in phần tổng hợp toàn bộ (giữ gọn tương thích với luồng hiện tại).

### 5.2. Kênh 2 — Markdown Memo (`README.md`) *(Mức 1)*
Khi `period_mode in {"monthly", "quarterly"}`, thứ tự các mục trong `README.md`:
1. `## 1) Run Profile` (ghi rõ `Report Period Mode: monthly / quarterly`).
2. `## 2) Periodic Breakdown (Monthly / Quarterly)` — bảng Markdown từng kỳ theo trình tự thời gian.
3. `## 3) Period Distribution Diagnostics` — tỷ lệ kỳ thắng, best/worst, streak kỳ lỗ, mean/median.
4. `## 4) Full Backtest Consolidated Summary` — bảng KPI tổng toàn thời gian + kết quả đối soát (`Reconciliation: PASS`). *(Nếu `mode == "portfolio"`, ghi chú thêm đường dẫn file CSV chi tiết từng leg theo kỳ.)*
5. `## 5) Execution Quality`
6. `## 6) Institutional Risk Notes & Suggested Next Checks`

*(Khi `period_mode == "full"`, giữ nguyên bố cục `README.md` hiện tại.)*

### 5.3. Kênh 3 — File CSV Theo Kỳ *(Mức 1 + Mức 2 cho Portfolio)*
Khi `period_mode in {"monthly", "quarterly"}` và `save_periodic_csv: true` (kèm `output.save_trades_csv: true`):
1. **Mọi mode (`single`, `portfolio`, `paper`) — Mức 1:**
   - Xuất `<run_slug>_periods_monthly.csv` hoặc `<run_slug>_periods_quarterly.csv` chứa từng dòng kỳ theo thứ tự thời gian và **1 dòng tổng kết `TOTAL` ở dòng cuối cùng**.
   - Ghi đường dẫn tại `payload["artifacts"]["periodic_csv"]`.
2. **Riêng `portfolio` mode — Mức 2:**
   - Xuất thêm `<run_slug>_periods_monthly_legs.csv` hoặc `<run_slug>_periods_quarterly_legs.csv` chứa toàn bộ bảng `leg_periods` (sắp xếp theo `period` tăng dần, rồi theo `portfolio_pnl_contribution` giảm dần trong mỗi kỳ).
   - Ghi đường dẫn tại `payload["artifacts"]["periodic_legs_csv"]`.

### 5.4. Kênh 4 — Biểu đồ (`visualization.py`)
- Truyền `period_mode` vào `save_backtest_visualizations(..., period_mode=...)`:
  - Panel `[1, 0]` của `*_dashboard.<fmt>` tự động vẽ:
    - **Quarterly Returns (%)** khi `period_mode == "quarterly"` (trục ngang hiển thị nhãn `YYYY-Q1`..`Q4` gọn, không chồng chữ).
    - **Monthly Returns (%)** khi `period_mode in {"monthly", "full"}`.
  - **Sửa lỗi thiếu kỳ đầu tiên**: tính chuỗi periodic returns dùng chung logic `start_eq = initial_capital` (kỳ 1) và carry-over `prev_end_eq` (các kỳ tiếp theo) thay vì `pct_change().dropna()`.
- Không sinh thêm biểu đồ heatmap hay ảnh riêng cho từng tháng/quý.

---

## 6. Xử Lý Ca Biên (Edge Cases Matrix)

| Ca biên | Hành vi bắt buộc |
|---|---|
| Backtest ngắn hơn 1 tháng (ví dụ 10 ngày) | Tạo đúng 1 kỳ với `is_partial: true`, `period_return == full total_return`, đối soát `PASS`. |
| 0 lệnh đóng trong toàn backtest hoặc trong 1 kỳ cụ thể | Không lỗi chia 0; `total_trades = 0`, `win_rate = 0.0`, `profit_factor = 0.0`, nhưng **vẫn tính đúng** `period_return`, `equity_change`, `period_max_drawdown` từ `equity_curve` mark-to-market. |
| Lệnh mở ở kỳ $k$, đóng ở kỳ $k+2$ | Kỳ $k$: `opened_trades += 1`, `carried_open_trades += 1`, `total_trades = 0`, `period_return` phản ánh MTM. Kỳ $k+1$: `carried_open_trades += 1`, MTM tiếp tục ghi nhận. Kỳ $k+2$: `total_trades += 1`, ghi nhận `realized_pnl`. Tổng biến động equity 3 kỳ khớp chính xác tổng PnL lệnh. |
| 100% lệnh thắng trong kỳ (`gross_loss == 0`, `gross_profit > 0`) | `profit_factor = None`, `profit_factor_infinite = True`, hiển thị `INF` trên bảng CLI/Markdown, JSON hợp lệ 100%. |
| Đường vốn phẳng (`std == 0`) hoặc kỳ có `< min_bars_for_period_sharpe` bars | `sharpe_ratio = None` (hiển thị `n/a`), không phát sinh `NaN`/`Inf`. |
| Phá sản (`equity <= 0` giữa chừng) | Dừng chia vốn âm (`period_return = 0.0` cho các kỳ có `start_equity <= 0`), gắn cờ `bankrupt: true`, không crash. |
| Portfolio đa leg khác lịch giao dịch (VD Crypto 24/7 + Equity 252 ngày) | Tính bar-level contribution trên `combined_index` hợp nhất với `ffill` như `_combine_equity_curves`, đảm bảo $\sum_i \text{Contribution\$}_{i, k} - \text{RebalanceCost}_k = \Delta E_k$ khớp chính xác cho từng kỳ. |
| `equity_curve` là `None` hoặc rỗng | Trả về `periods: []`, `period_count: 0`, `reconciliation.passed = False` kèm lý do rõ ràng; không crash. |
| Timestamp tz-naive vs tz-aware | Ép chuẩn hóa về UTC nhất quán cho cả `equity_curve.index` và `trade.entry_time/exit_time`. |

---

## 7. Kế Hoạch Kiểm Thử & Tiêu Chí Nghiệm Thu (Acceptance Criteria)

### 7.1. Unit Tests bắt buộc (`tests/test_periodic_reporting.py`)
1. **Compounding & Accounting Conservation Test:** Chuỗi equity 15 tháng nhiều biến động $\rightarrow$ kiểm tra cả `monthly` và `quarterly`:
   - $\prod (1 + R_k) - 1 == R_{\text{full}}$ (sai số `< 1e-6`).
   - $\sum \Delta E_k == E_{\text{final}} - E_{\text{initial}}$.
   - $\sum N_{\text{closed}, k} == N_{\text{full}}$ và $\sum \text{RealizedPnL}_k == \text{RealizedPnL}_{\text{full}}$.
   - $\min(\text{global\_max\_drawdown}_k) == \text{max\_drawdown}_{\text{full}}$.
2. **Cross-Boundary Trade Test:** Lệnh mở tháng 1, giữ qua tháng 2 (biến động MTM), đóng tháng 3 $\rightarrow$ xác minh đúng `opened_trades`, `carried_open_trades`, `total_trades`, `realized_pnl`, `unrealized_pnl_delta`.
3. **Portfolio Level-2 Attribution Conservation Test:** Portfolio 3 leg có trọng số khác nhau + `rebalance_cost_bps > 0` $\rightarrow$ xác minh tại **mọi** tháng/quý:
   - $\sum_i \text{portfolio\_pnl\_contribution}_{i, k} - \text{rebalance\_cost}_k == \Delta E_k$ (sai số `< 1e-6`).
   - Kiểm tra cả nhánh fallback `target_weight_estimate` khi gọi report trực tiếp không có `attribution_data`.
   - Xác minh file `*_periods_<mode>_legs.csv` được tạo ra trong portfolio mode và **không** làm phình bảng Mức 1 trên Terminal/`README.md`.
4. **Edge Cases Test:** 0 trades, 100% win (`profit_factor_infinite`), flat equity, short partial period (`< 5` bars $\rightarrow$ `sharpe_ratio is None`), bankruptcy (`equity <= 0`), tz-naive/UTC mixed timestamps, JSON serialization hợp lệ không chứa `NaN`/`Infinity`.
5. **Report, Config, CLI & Visualization Integration Test:**
   - Load YAML `reporting.period_mode` (mặc định `"monthly"`, nhận `"quarterly"`, `"full"`, alias `M`/`Q`, lỗi `ValueError` với giá trị sai).
   - CLI override `--report-period quarterly` ưu tiên cao hơn YAML.
   - Thứ tự hiển thị trên terminal và `README.md`: phần `PERIOD-BY-PERIOD` luôn xuất hiện **trước** phần `FULL BACKTEST CONSOLIDATED SUMMARY`.
   - Xuất file `*_periods_monthly.csv` / `*_periods_quarterly.csv` có dòng `TOTAL` ở cuối.
   - `visualization.py` vẽ panel **Monthly Returns (%)** và **Quarterly Returns (%)** không bỏ sót kỳ đầu tiên.
6. **Regression Test:** Toàn bộ bộ test hiện có (`unittest discover -s tests`) PASS 100%.

### 7.2. Lộ trình Triển khai Theo Stage (`staged-task-execution`)
Thực hiện theo quy trình phân tách Stage tại `docs/plans/<YYYYMMDD>_periodic-backtest-reporting/`:
- **Stage 0 (Plan):** Khóa danh sách file chỉnh sửa, chữ ký hàm và thứ tự thực thi chi tiết (chỉ đọc, chưa sửa code).
- **Stage 1 (Domain, Application & Config):** Nâng cấp `quantsystem/domain/services/reporting.py` (`build_periodic_breakdown`, `build_portfolio_leg_periodic_breakdown`, sửa boundary carry-over, hỗ trợ `Q`, reconciliation), `quantsystem/application/use_cases/run_portfolio_backtest.py` (ghi nhận `attribution_data` bar-level), và `quantsystem/config/runtime.py` (`ReportConfig.period_mode`).
- **Stage 2 (Reporting, Visualization & CLI):** Cập nhật `reporting/helpers/sections.py`, `strategy_run_standard.py`, `portfolio_institutional_standard.py`, `visualization.py`, và `interfaces/cli/backtest_cli.py` (CLI flags, terminal printer Mức 1, `README.md` Mức 1, xuất CSV Mức 1 + Mức 2).
- **Stage T (Test & Verify):** Viết `tests/test_periodic_reporting.py`, chạy toàn bộ unit test + chạy thực nghiệm CLI cho `single` và `portfolio` ở cả 2 chế độ `monthly` & `quarterly`.
- **Stage D (Docs & Review):** Review kiến trúc/edge cases và cập nhật tài liệu hướng dẫn người dùng.

### 7.3. Ghi chú Triển khai Thực tế & Kết quả Nghiệm thu (2026-11-30)
- **Tách module trình bày CLI (`quantsystem/interfaces/cli/report_formatter.py`):** Toàn bộ logic định dạng Terminal (`table` / `detailed`), sinh `README.md` theo trình tự từng kỳ $\rightarrow$ `Full Backtest Consolidated Summary`, và tạo DataFrame xuất CSV Mức 1 (`*_periods_<mode>.csv` kèm dòng `TOTAL`) + Mức 2 (`*_periods_<mode>_legs.csv`) được tách khỏi `backtest_cli.py` để giữ tầng CLI gọn nhẹ và dễ kiểm thử độc lập.
- **Đồng bộ sổ cái cuối kỳ (`quantsystem/domain/services/backtest_engine.py`):** Bổ sung `_sync_terminal_equity_record()` ngay sau `_close_all_positions(..., reason="end_of_backtest")` để đồng bộ `self.equity`, `self._hwm` và bản ghi cuối `self.equity_history[-1]` (`equity`, `capital`, `high_water_mark`, `drawdown`, `open_positions`) khớp tuyệt đối với `final_capital` sau khi trừ phí/slippage tất toán cuối kỳ (giảm `equity_diff` từ `$31.60` xuống `0.0`).
- **Kết quả nghiệm thu cuối cùng:**
  - `compileall`: **PASS** (`main.py`, `quantsystem`, `tests`).
  - `unittest discover`: **80/80 PASS** (`60/60` test hồi quy cũ + `20/20` test nghiệm thu mới tại `tests/test_periodic_reporting.py`).
  - Real-data CLI smoke tests: **6/6 PASS** (`single` `monthly` / `quarterly` / `quarterly + detailed` / `full`, và `portfolio` `monthly` / `quarterly`) — toàn bộ đạt strict JSON (`allow_nan=False`), `Reconciliation: PASS` (`equity_diff = 0.0`, `return_diff <= 4.58e-16`), và Portfolio Mức 2 `exact_drifted_weight` (`max_leg_diff <= 1.80e-10`).
