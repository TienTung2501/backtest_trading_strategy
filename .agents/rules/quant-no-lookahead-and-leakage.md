---
trigger: model_decision
description: "Luật chống Look-Ahead Bias, Data Leakage, Point-in-Time (PIT) violation và Survivorship/Selection Bias trong nghiên cứu định lượng, feature engineering, signal generation, backtest và ML chuỗi thời gian (no look-ahead bias, causal alignment, purged embargoed split, point-in-time)."
---

# Rule: Chống Look-Ahead Bias & Data Leakage (No Look-Ahead & Causality)

## 1. Phạm vi áp dụng
Áp dụng **bắt buộc** khi thiết kế, viết mã hoặc kiểm toán feature, chỉ báo kỹ thuật, tín hiệu giao dịch, chiến lược đa khung thời gian (MTF), mô hình ML chuỗi thời gian, universe selection và *Execution Simulator*.

## 2. Quy tắc bắt buộc (MUST / NEVER)

### 2.1 Nhân quả giữa Tín hiệu & Khớp lệnh (Signal-to-Execution Causality)
- **MUST** đảm bảo tín hiệu tính từ dữ liệu đóng cửa bar `t` (`close[t]`, `high[t]`, `low[t]`, `volume[t]`) chỉ được gửi lệnh và khớp sớm nhất tại `open[t+1]` (hoặc bar/tick kế tiếp).
- **NEVER** khớp lệnh tại `close[t]` bằng chính tín hiệu phụ thuộc thông tin hoàn tất tại cuối bar `t`, trừ khi chứng minh có cơ chế khớp phiên đóng cửa (MOC/auction) với tín hiệu chốt trước thời điểm cắt lệnh (*cutoff*).
- **MUST** căn chỉnh dữ liệu đa khung thời gian (HTF resampling) theo nguyên tắc nhân quả: chỉ dùng bar HTF **đã đóng hoàn toàn** trước timestamp hiện tại; chỉ cho phép *forward-fill* (`ffill`) từ quá khứ, **NEVER** dùng bar HTF đang chạy dở hoặc *backward-fill* (`bfill`).

### 2.2 Biến đổi Nhân quả & Chống Rò rỉ Huấn luyện (Causal Transforms & ML Leakage)
- **NEVER** dùng cửa sổ căn giữa (`center=True`), phép dịch tương lai (`shift(-k)`), `.bfill()`, hoặc bộ lọc hai chiều (*two-sided filter*) trong tính toán feature/signal.
- **NEVER** tính thống kê toàn mẫu (mean, std, min/max, quantile, PCA, scaler, clustering, regime HMM, volatility normalization) trên toàn bộ chuỗi trước khi tách Train/Test.
- **MUST** fit mọi bộ chuẩn hóa, tham số mô hình và bộ mã hóa nghiêm ngặt trên tập huấn luyện hoặc cửa sổ quá khứ (`expanding`/`rolling` causal) rồi transform tiến về phía trước.
- **MUST** áp dụng *Purging* (loại mẫu train có nhãn chồng lấn thời gian với tập test) và *Embargo* (vùng đệm sau tập test) khi đánh giá mô hình có nhãn đa kỳ (*multi-bar horizon / triple-barrier*).

### 2.3 Point-in-Time (PIT) & Chống Thiên lệch Chọn mẫu theo Lớp tài sản
- **Equities / ETF**: **MUST** bao gồm cả mã đã hủy niêm yết (*delisted*) trong universe lịch sử để chống *survivorship bias*; dữ liệu tài chính/fundamental **MUST** gắn mốc *announcement/filing timestamp* thực tế (as-reported), **NEVER** gắn theo ngày kết thúc quý tài chính hay dùng số liệu đã điều chỉnh hồi tố (*restated*).
- **Crypto 24/7**: **NEVER** chọn rổ tài sản backtest chỉ dựa trên danh sách top vốn hóa hoặc thanh khoản ở hiện tại; universe tại thời điểm `t` **MUST** chỉ gồm các cặp đã niêm yết và đủ thanh khoản thực tế tại `t`.
- **Futures / FX**: **MUST** xây dựng chuỗi nối hợp đồng (*continuous contract*) chỉ từ hợp đồng đang giao dịch tại `t` theo lịch *roll* biết trước; **NEVER** chọn điểm roll bằng cách nhìn khối lượng/giá tương lai.

## 3. Kiểm chứng nhanh
- [ ] **Truncation / Prefix Invariance Test**: Cắt dữ liệu tại mốc `T` bất kỳ, chạy lại signal/equity đến `T` phải trùng khớp **100%** với kết quả đến `T` khi chạy trên toàn chuỗi `T + N`.
- [ ] Kiểm tra mã nguồn: không có `shift(-`, `bfill`, `center=True`, hoặc `fit_transform` chạy trên toàn chuỗi trước khi chia tập.
- [ ] Mọi tín hiệu dựa trên `close[t]` đều khớp sớm nhất ở `t+1`; dữ liệu HTF chỉ lộ diện sau khi bar HTF đóng hoàn toàn.
- [ ] Universe lịch sử và dữ liệu cơ bản/hợp đồng phản ánh đúng trạng thái *Point-in-Time* cho lớp tài sản tương ứng.
