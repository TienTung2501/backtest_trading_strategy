---
name: position-sizing-and-risk-engine
description: "Thiết kế, hiệu chỉnh và kiểm toán lớp định cỡ vị thế và động cơ rủi ro đa tầng cho hệ thống giao dịch định lượng (position sizing, risk engine, Volatility Targeting, EWMA/ATR volatility estimator, Fractional/Half-Kelly, Chandelier/ATR stop, drawdown de-risking, leverage cap, circuit breaker, position inertia). Kích hoạt khi quy đổi tín hiệu/dự báo thành khối lượng vị thế, thiết kế hoặc nâng cấp Risk Engine, chuẩn hóa rủi ro giữa các tài sản, hoặc xử lý drawdown và rủi ro đuôi vượt mức kiểm soát."
---

# Skill: Thiết Kế Position Sizing & Động Cơ Rủi Ro Đa Tầng

## Mục tiêu & Khi nào áp dụng
Chuyển đổi dự báo không thứ nguyên từ lớp Signal/Forecast thành khối lượng vị thế mục tiêu nhất quán rủi ro, đồng thời thiết lập hàng rào kiểm soát rủi ro độc lập nhiều tầng nhằm bảo vệ vốn trong cả chế độ bình thường lẫn sự kiện đuôi (tail events). Áp dụng sau khi giả thuyết alpha đã tách bạch khỏi sizing hoặc khi kiểm toán/nâng cấp lớp quản trị rủi ro.

## Bước 0: Self-Discovery & Gap Check (Bắt buộc)
Trước khi thiết kế hoặc hiệu chỉnh, **MUST** khảo sát codebase hiện hành để ánh xạ và lập bảng **Gap Analysis** so với chuẩn quỹ định lượng:
1. **Tách lớp kiến trúc**: Lớp Sizing & Risk có tách độc lập khỏi lớp Signal/Forecast không, hay đang trộn cứng công thức khối lượng/stop-loss trong logic tạo tín hiệu?
2. **Mô hình định cỡ hiện tại**: Đang dùng fixed notional, fixed fractional, ATR-based hay Volatility Targeting? Có chặn sàn biến động (`vol_floor`) và làm tròn theo lot/tick/min-notional không?
3. **Động cơ rủi ro đa tầng**: Hiện đã có đủ 3 tầng phòng vệ chưa — *(Tầng 1: Giới hạn đơn tài sản/lệnh)*, *(Tầng 2: Kiểm soát drawdown/chiến lược)*, *(Tầng 3: Circuit breaker/đòn bẩy/ký quỹ toàn tài khoản)*?
4. **Ràng buộc lớp tài sản**: Có xử lý đặc thù thanh lý/funding (*Crypto 24/7*), gap qua đêm/short borrow (*Equities/ETF*), hay contract multiplier/initial-maintenance margin (*Futures/FX*) chưa?
- Xuất bảng `Thành phần chuẩn | Hiện trạng codebase | Mức độ thiếu hụt (CRITICAL/MAJOR/MINOR) | Hành động đề xuất`.

## Bước 1: Chuẩn hóa Dự báo & Ước lượng Biến động Nhân quả
- **Dự báo không thứ nguyên**: Đảm bảo đầu vào từ lớp Signal là đại lượng chuẩn hóa có biên chặn cứng (ví dụ thang `[-20, +20]` với kỳ vọng tuyệt đối $\approx 10$, hoặc thang `[-1, +1]`), tránh đầu vào chưa chuẩn hóa gây phình đòn bẩy đột ngột.
- **Ước lượng biến động nhân quả (Causal Volatility)**:
  - Chỉ dùng dữ liệu tính đến thời điểm $t$ (tuyệt đối không look-ahead); ưu tiên kết hợp biến động ngắn hạn (EWMA nhanh / ATR) và dài hạn (rolling dài hơn) để vừa phản ứng kịp khi sốc vừa tránh tăng đòn bẩy quá đà lúc thị trường yên ắng bất thường.
  - Áp **sàn biến động (`vol_floor`)** và chuẩn hóa năm đúng lớp tài sản (`365` ngày cho Crypto 24/7, `252` cho Equities/ETF, `252–260` cho Futures/FX).
  - Tham chiếu chi tiết công thức và tham số khởi điểm tại [sizing_models.md](./references/sizing_models.md).

## Bước 2: Lựa chọn Mô hình Sizing & Cơ chế Chống Nhiễu Giao dịch
- Chọn mô hình phù hợp với bản chất chiến lược (xem công thức chi tiết trong [sizing_models.md](./references/sizing_models.md)):
  - **Volatility Targeting** *(khuyến nghị mặc định cho CTA / Trend-Following / Systematic đa tài sản)*: Quy đổi vị thế tỷ lệ nghịch với biến động dự báo để mọi tài sản đóng góp rủi ro đồng đều theo mục tiêu $\sigma_{\text{target}}$.
  - **ATR / Risk-per-Trade Sizing** *(cho chiến lược có điểm vô hiệu hóa cấu trúc rõ ràng)*: Xác định khối lượng theo ngân sách lỗ tối đa mỗi lệnh $r_{\text{trade}}$ chia cho khoảng cách dừng lỗ $k \cdot \text{ATR}$.
  - **Fractional Kelly**: Chỉ dùng làm tham chiếu cận trên lý thuyết và **bắt buộc cắt giảm** còn $0.25\times - 0.5\times$ Full Kelly kèm trần đòn bẩy cứng vì sai số ước lượng $\mu, \sigma$ dễ dẫn tới rủi ro phá sản.
- **Position Inertia / Rebalance Buffer**: Chỉ phát lệnh điều chỉnh khi độ lệch vị thế mục tiêu vượt vùng đệm (ví dụ $|\text{target} - \text{current}| > \delta \cdot \text{avg\_position}$) nhằm triệt tiêu giao dịch vặt ăn mòn chi phí.
- **Quy đổi đơn vị giao dịch thực tế**: Áp dụng contract multiplier, tỷ giá quy đổi đồng tiền định giá (quote-to-base FX), bước nhảy lot (`lot_step`), giá trị lệnh tối thiểu (`min_notional`) và làm tròn theo hướng bảo thủ (round down để không vượt hạn mức rủi ro).

## Bước 3: Thiết kế Động cơ Rủi ro 3 Tầng (Layered Risk Controls)
Xây dựng các lớp kiểm soát độc lập, có quyền phủ quyết (veto/clip) đầu ra của Sizing:
1. **Tầng 1 — Trade & Instrument Level**:
   - Trần trọng số/danh nghĩa tối đa trên từng tài sản; giới hạn khối lượng theo tỷ lệ thanh khoản (% ADV hoặc độ sâu sổ lệnh).
   - Cơ chế thoát rủi ro (ATR / Chandelier trailing stop, time stop, volatility breakout stop) **phải tương thích với giả thuyết alpha** (tránh đặt stop quá chật phá vỡ phân phối lệch phải của Trend-Following).
2. **Tầng 2 — Strategy & Drawdown Level**:
   - **Drawdown De-risking bậc thang (Smooth Throttle)**: Hạ dần hệ số quy mô vị thế khi drawdown vượt các ngưỡng mềm, tránh cơ chế bật/tắt cứng (on/off cliff) gây cắt lỗ đúng đáy và bỏ lỡ nhịp phục hồi.
   - Cơ chế khôi phục quy mô có điều kiện (step-up theo đỉnh mới hoặc chuỗi hiệu suất ổn định).
3. **Tầng 3 — Account & Portfolio Circuit Breaker (Hard Caps)**:
   - Giới hạn cứng cho Gross Leverage, Net Exposure, Margin Utilization, giới hạn lỗ ngày/tuần và Max Portfolio Drawdown **fail-closed** (dừng mở mới hoặc đưa về trạng thái phòng thủ an toàn).
   - **Đặc thù lớp tài sản**:
     - *Crypto 24/7*: Duy trì đệm thanh lý (liquidation buffer) rộng, giới hạn rủi ro funding rate cực đoan và phân tán rủi ro sàn/collateral.
     - *Equities/ETF*: Tính rủi ro gap qua đêm (overnight gap risk), giới hạn đòn bẩy Reg-T/Portfolio Margin và rủi ro bị thu hồi cổ phiếu mượn (short recall).
     - *Futures/FX*: Theo dõi tỷ lệ initial vs maintenance margin, gap mở phiên cuối tuần và rủi ro khóa trần/sàn thanh khoản (limit-up/limit-down).

## Bước 4: Kiểm chứng Ablation & Stress Test Sizing
- **Ablation Study bắt buộc**: Đo hiệu suất ròng theo 3 cấu hình tách bạch trên cùng tập dữ liệu:
  1. *Raw Signal (Fixed Unit / Equal Notional)* →
  2. *+ Volatility/ATR Sizing* →
  3. *+ Layered Risk Overlay (Caps, Stop, DD Throttle)*.
- **Kiểm tra tác dụng phụ (Side-Effect Audit)**:
  - Xác minh lớp Risk có thực sự cắt giảm đuôi lỗ (95th/99th Tail Loss, MaxDD, Ulcer Index) mà không hủy diệt kỳ vọng lợi nhuận hay đẩy turnover tăng vọt không?
  - Chạy stress test kịch bản biến động tăng đột biến `2x–3x`, gap qua đêm/cuối tuần lớn và chuỗi thua liên tiếp dài hơn lịch sử.

## Đầu ra chuẩn & Tiêu chí chấp nhận
1. **Bảng Gap Analysis** so sánh lớp Sizing/Risk hiện tại với chuẩn 3 tầng.
2. **Bản đặc tả Sizing & Risk Engine**: Công thức ước lượng vol, công thức định cỡ, bảng ngưỡng 3 tầng theo lớp tài sản, quy tắc buffer & làm tròn lot.
3. **Bảng Ablation & Stress Test**: So sánh CAGR, Sharpe, MaxDD, Ulcer Index, Tail Loss 99%, Turnover và Max Margin Utilization giữa các cấu hình.
4. **Verdict**: `APPROVED FOR PORTFOLIO LAYER` | `RECALIBRATE — EXCESSIVE DRAG OR TAIL RISK` | `BLOCKED — MISSING HARD CAPS`.

## Nguyên tắc bất biến
- **NEVER** dùng thông tin tương lai (full-sample volatility hay future ATR) để tính kích thước vị thế.
- **NEVER** dùng Full Kelly không giới hạn hoặc bỏ qua `vol_floor` khiến vị thế nổ tung ở giai đoạn biến động thấp.
- **MUST** giữ lớp Risk Engine độc lập hoàn toàn để có thể đưa vị thế về `0` mà không sửa mã nguồn chiến lược.
