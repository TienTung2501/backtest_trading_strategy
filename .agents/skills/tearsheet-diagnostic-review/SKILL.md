---
name: tearsheet-diagnostic-review
description: "Đọc hiểu, phân tích chuyên sâu và chẩn đoán nguyên nhân gốc rễ từ báo cáo hiệu suất định lượng (tearsheet diagnostic review, Sharpe, Sortino, Calmar, CAGR, MaxDD, drawdown duration, Ulcer Index, profit factor, payoff ratio, hit rate, skewness, kurtosis, tail ratio, turnover, regime attribution, equity curve pathology). Kích hoạt sau khi backtest đã vượt qua Forensic Audit hoặc trên báo cáo Paper/Live để đánh giá chất lượng thực sự của lợi nhuận, phát hiện bệnh lý đường cong vốn và quyết định hướng cải tiến dựa trên bằng chứng."
---

# Skill: Đọc Hiểu & Chẩn Đoán Báo Cáo Hiệu Suất (Tearsheet Diagnostic Review)

## Mục tiêu & Khi nào áp dụng
Giải phẫu báo cáo hiệu suất (tearsheet) vượt ra ngoài vài con số bề mặt như CAGR hay Sharpe để xác định nguồn gốc thật sự của lợi nhuận, cấu trúc phân phối rủi ro đuôi, độ nhạy chi phí và các "bệnh lý đường cong vốn" (equity curve pathologies). Áp dụng **sau khi** backtest đã vượt qua kiểm toán pháp y (`backtest-forensic-audit`) hoặc trên báo cáo định kỳ của Paper/Live trading.

## Bước 0: Self-Discovery & Gap Check (Bắt buộc)
Trước khi nhận định chất lượng chiến lược, **MUST** khảo sát hệ thống báo cáo hiện có trong codebase để lập bảng **Gap Analysis**:
1. **Độ đầy đủ chỉ số**: Tearsheet hiện tại đã xuất đủ 5 trụ cột chưa *(Return/Risk-Adjusted, MTM Drawdown/Underwater, Trade Distribution & Higher Moments, Gross vs Net & Turnover, Attribution theo năm/tài sản/regime)*?
2. **Chuẩn tính toán**: Công thức annualization có khớp đúng lớp tài sản (`365` Crypto, `252` Equities, `252–260` Futures/FX) không? MaxDD có tính trên đường cong equity MTM hay chỉ trên closed trades?
3. **Chuẩn đối chiếu (Benchmarking)**: Có đặt cạnh chuẩn đối chiếu phù hợp (*Buy & Hold* cùng tài sản, *Risk-Free/Cash*, hoặc *Equal-Weight* danh mục) và có hiển thị đường cong Underwater không?
- Xuất bảng `Chỉ số / Góc nhìn chuẩn | Có sẵn trong báo cáo hiện tại? | Rủi ro diễn giải sai | Cần tính bổ sung trước khi kết luận`.

## Bước 1: Kiểm tra Điều kiện Tiền đề & Ngữ cảnh Mẫu
- **Cổng pháp y**: Nếu phát hiện chỉ số phi thực tế (Sharpe $> 3.0$ ở khung daily/swing, đường cong thẳng tắp bất thường, chi phí gần bằng 0), **DỪNG** chẩn đoán hiệu suất và chuyển ngược về `backtest-forensic-audit`.
- **Xác minh cơ sở dữ liệu**:
  - Mọi kết luận chính **MUST** dựa trên lợi nhuận **ròng (Net of all costs)** sau phí, trượt giá, spread, funding/borrow/roll.
  - Ghi rõ độ dài mẫu (số năm, số chế độ thị trường đi qua), số giao dịch độc lập ($N_{\text{trades}}$), và số lần thử nghiệm ($N_{\text{trials}}$) nếu có để đánh giá độ bất định thống kê của Sharpe.
  - Xác định đúng **phong cách chiến lược** (*Trend-Following/CTA*, *Mean-Reversion/Stat-Arb*, *Carry/Factor*) và **lớp tài sản** (*Crypto 24/7*, *Equities/ETF*, *Futures/FX*) trước khi đối chiếu ngưỡng trong [metric_benchmarks.md](./references/metric_benchmarks.md).

## Bước 2: Chẩn đoán 5 Trụ cột Hiệu suất (5-Pillar Diagnostic)
Phân tích có hệ thống theo đủ 5 trụ cột (đối chiếu công thức & ngưỡng tham khảo tại [metric_benchmarks.md](./references/metric_benchmarks.md)):
1. **Trụ cột 1 — Return & Risk-Adjusted Edge**:
   - Đánh giá CAGR, Annualized Volatility, Sharpe Ratio, Sortino Ratio, Calmar/MAR Ratio và Information Ratio so với Benchmark.
   - Tách **Alpha vs Beta**: hồi quy lợi nhuận chiến lược theo thị trường cơ sở (ví dụ BTC cho Crypto, chỉ số chuẩn cho Equities) để xác nhận lợi nhuận không phải chỉ là *Long Beta có đòn bẩy*.
2. **Trụ cột 2 — Drawdown & Underwater Profile**:
   - Xem đồng thời MaxDD (MTM), Average Drawdown, Ulcer Index, **Longest Underwater Duration** (thời gian lâu nhất không vượt đỉnh cũ) và tần suất rơi vào vùng đau đớn (pain ratio).
   - Một chiến lược có Sharpe khá nhưng Underwater kéo dài 2–3 năm thường thất bại về mặt tâm lý và rủi ro rút vốn thực tế.
3. **Trụ cột 3 — Trade Distribution, Expectancy & Higher Moments**:
   - Đánh giá Hit Rate, Payoff Ratio ($\text{Avg Win} / |\text{Avg Loss}|$), Profit Factor, Expectancy ròng theo đơn vị rủi ro (`R`), và độ tập trung lợi nhuận vào Top 5% lệnh tốt nhất.
   - Kiểm tra **Skewness, Excess Kurtosis và Tail Ratio (95th / |5th|)**:
     - *Trend-Following* chuẩn thường có Hit Rate thấp ($35\% - 45\%$), Payoff Ratio cao ($> 2.0$), **Positive Skewness**.
     - *Mean-Reversion / Short-Vol* thường có Hit Rate cao ($60\% - 75\%$), Sharpe bề mặt đẹp nhưng **Negative Skewness & Fat Left Tail** (nguy cơ bốc hơi nhiều năm lãi chỉ trong một cú sốc).
4. **Trụ cột 4 — Cost Drag & Turnover Efficiency**:
   - So sánh **Gross vs Net** (CAGR, Sharpe, Expectancy); đo **Cost-to-Gross-Profit Ratio**, chi phí bình quân (bps/trade) so với edge trung bình mỗi giao dịch và Annual Turnover.
   - Nếu chi phí ăn $> 35\% - 40\%$ lợi nhuận gộp hoặc edge mỗi lệnh quá mỏng ($< 10 - 15\text{ bps}$ với chiến lược không phải HFT), chiến lược rất dễ chết trong thực tế khi trượt giá tăng nhẹ.
5. **Trụ cột 5 — Temporal, Asset & Regime Attribution**:
   - Phân rã lợi nhuận theo **từng năm lịch / từng quý**, **từng tài sản**, **Long vs Short**, và theo **chế độ thị trường** (*Trending vs Sideways*, *High-Vol vs Low-Vol*, *Bull vs Bear*).
   - Kiểm tra xu hướng **Alpha Decay**: hiệu suất có suy giảm liên tục trong 2–3 năm gần nhất khi thị trường hiệu quả hơn không?

## Bước 3: Nhận diện Bệnh lý Đường cong Vốn (Equity Curve Pathologies)
Đối chiếu các triệu chứng định lượng với bảng **8 Bệnh lý Kinh điển** trong [metric_benchmarks.md](./references/metric_benchmarks.md) (ví dụ: *Smooth-Line Negative Skew*, *One-Hit Wonder*, *Cost Bleed*, *Alpha Decay*, *Disguised Beta*, *Endless Underwater*, *Single-Asset Concentration*, *Vol-Regime Fragility*).

## Bước 4: Bản đồ Nguyên nhân Gốc rễ & Kế hoạch Hành động Có Bằng Chứng
Gắn từng vấn đề phát hiện về **đúng lớp kiến trúc chịu trách nhiệm** (tuyệt đối không đề xuất tinh chỉnh tham số ngẫu nhiên để làm đẹp số):
- **Signal / Alpha Layer**: Edge gộp yếu, alpha suy giảm theo thời gian, lệch hẳn về một phía thị trường → xem lại giả thuyết kinh tế hoặc lọc regime.
- **Position Sizing & Risk Layer**: Biến động đường cong vốn không đồng đều, MaxDD/Tail Loss lớn hơn mục tiêu, chuỗi lỗ sâu → kiểm tra Vol Targeting, `vol_floor`, stop/throttle.
- **Portfolio Allocation Layer**: Một tài sản/nhóm chi phối $> 50\%$ PnL hoặc rủi ro, tương quan cụm tăng vọt khi giảm → rà soát trọng số, ENB, IDM cap.
- **Execution & Cost Layer**: Gross đẹp nhưng Net kém, turnover quá cao → áp dụng rebalance buffer/inertia, tối ưu loại lệnh hoặc giảm tần suất khung thời gian.

## Đầu ra chuẩn & Tiêu chí chấp nhận
1. **Bảng Gap Analysis** của hệ thống báo cáo hiện tại.
2. **Bảng Chẩn đoán 5 Trụ cột** (Net vs Gross, so sánh với Benchmark, theo phong cách & lớp tài sản).
3. **Danh sách Bệnh lý Phát hiện** kèm bằng chứng số liệu và lớp kiến trúc gốc rễ.
4. **Kế hoạch hành động ưu tiên** (tối đa 3 hành động có giả thuyết kiểm chứng rõ ràng).
5. **Verdict**: `HEALTHY — ADVANCE` | `MIXED — TARGETED FIX` | `STRUCTURALLY WEAK — REDESIGN OR RETIRE`.

## Nguyên tắc bất biến
- **NEVER** đánh giá chiến lược chỉ bằng CAGR hoặc Sharpe đơn lẻ mà bỏ qua Skewness, MaxDD duration, Cost Drag và Benchmark Beta.
- **NEVER** đề xuất tối ưu tham số trên cùng tập dữ liệu chỉ để "làm đẹp" chỉ số yếu trên tearsheet.
- **MUST** tách rõ kết luận trên mẫu *In-Sample* với *Out-of-Sample / Paper / Live*.
