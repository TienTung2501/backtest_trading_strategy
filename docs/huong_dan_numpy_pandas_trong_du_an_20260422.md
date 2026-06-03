# Hướng Dẫn Dùng NumPy Và Pandas Trong QuantSystem (2026-04-22)

## 1. Mục tiêu tài liệu

Tài liệu này giải thích:

- NumPy và Pandas đang được dùng trong những nghiệp vụ nào của dự án.
- Vì sao chọn mỗi thư viện ở từng đoạn xử lý.
- Các điểm tối ưu hiệu năng và độ ổn định dữ liệu mà code hiện tại đang khai thác.

Phạm vi chính là luồng chạy thực tế trong hệ thống backtest/portfolio/reporting, không đi sâu vào các ví dụ tổng quát ngoài dự án.

## 2. Vai trò cốt lõi của từng thư viện

### Pandas

Pandas là lớp dữ liệu chính của hệ thống:

- `DataFrame` cho OHLCV, kết quả giao dịch, bảng metrics trung gian.
- `Series` cho equity curve, drawdown, returns, chỉ báo.
- `DatetimeIndex` để chuẩn hóa trục thời gian và đảm bảo các phép `resample`, `reindex`, `rolling` đúng ngữ nghĩa thị trường.

### NumPy

NumPy là lớp tính toán số học vector:

- Tăng tốc các phép toán thống kê trên mảng số (`sum`, `mean`, `quantile`, `cumsum`, `maximum.accumulate`).
- Giảm overhead vòng lặp Python khi xử lý nhiều giao dịch hoặc nhiều kịch bản mô phỏng.
- Tạo nền tảng toán học ổn định cho các chỉ số rủi ro/lợi nhuận.

## 3. Bản đồ nghiệp vụ dùng NumPy/Pandas

| Nghiệp vụ | Module chính | Dùng thư viện | Giá trị tối ưu |
|---|---|---|---|
| Đồng bộ dữ liệu thị trường | `quantsystem/application/use_cases/sync_market_data.py` | Pandas | Gộp nhiều batch bằng `concat`, sắp xếp theo thời gian, loại timestamp trùng nhanh và nhất quán. |
| Chuẩn hóa dữ liệu từ Yahoo | `quantsystem/infrastructure/market_data/yfinance_fetcher.py` | Pandas | Chuẩn cột OHLCV, xử lý `MultiIndex`, đồng bộ timezone UTC. |
| Lưu trữ/đọc Parquet và chống trùng | `quantsystem/infrastructure/market_data/parquet_feed.py` | Pandas | `read_parquet`, `concat`, `drop duplicate index`, `resample` OHLCV chuẩn thị trường. |
| Tính chỉ báo chiến lược | `quantsystem/strategy/builtin/trend_rider.py` | Pandas | `ewm`, `rolling`, `shift`, `concat` để tính EMA/ATR/Donchian theo vector. |
| Kết hợp equity danh mục | `quantsystem/application/use_cases/run_portfolio_backtest.py` | Pandas | `union index`, `reindex+ffill`, `pct_change`, nhân trọng số vector theo thời gian. |
| Tính metrics hiệu năng/rủi ro | `quantsystem/domain/services/performance_metrics.py` | NumPy + Pandas | NumPy xử lý mảng PnL/rủi ro, Pandas xử lý return theo chuỗi thời gian. |
| Monte Carlo thứ tự lệnh | `quantsystem/domain/services/monte_carlo.py` | NumPy | `permutation`, `cumsum`, `quantile` cho mô phỏng hàng nghìn kịch bản nhanh. |
| Biểu đồ và dashboard | `quantsystem/reporting/visualization.py` | NumPy + Pandas | `resample` monthly return, `rolling` Sharpe, xử lý NaN/Inf an toàn trước khi vẽ. |

## 4. Giải thích theo từng nghiệp vụ

### 4.1. Đồng bộ và chuẩn hóa dữ liệu đầu vào

#### Dùng gì trong code

- `SyncMarketDataUseCase.execute(...)` dùng `pd.concat(fetched_batches).sort_index()` và loại duplicate index bằng `~data.index.duplicated(keep="last")`.
- `YFinanceFetcher.fetch(...)` trả về `DataFrame` chuẩn `open/high/low/close/volume`, xử lý cả trường hợp cột dạng `MultiIndex`, và quy tất cả về UTC.

#### Vì sao tối ưu

- Gộp batch theo vector trong Pandas nhanh và ít lỗi hơn tự viết vòng lặp ghép từng dòng.
- Chuẩn hóa schema một lần ở tầng fetch giúp các tầng dưới (engine/strategy/report) không phải kiểm tra lại liên tục.
- Chuẩn timezone sớm giảm bug lệch phiên giao dịch khi resample hoặc so sánh khoảng thời gian.

### 4.2. Lưu trữ Parquet, truy vấn và làm sạch dữ liệu

#### Dùng gì trong code

- Đọc/ghi Parquet theo năm qua `pd.read_parquet(...)` và `to_parquet(...)`.
- Hợp nhất dữ liệu cũ/mới bằng `pd.concat(...)`, loại index trùng và `sort_index()`.
- Tái tạo metadata qua quét index thời gian.
- Resample từ 1m sang timeframe cao hơn bằng `resample(...).agg(...)` trong `_resample_ohlcv(...)`.

#### Vì sao tối ưu

- Parquet + Pandas cho throughput I/O tốt với dữ liệu time-series lớn.
- Partition theo năm giảm lượng dữ liệu cần đọc/ghi mỗi lần cập nhật.
- Dùng API `resample` với luật OHLCV chuẩn (`open:first`, `high:max`, `low:min`, `close:last`, `volume:sum`) giúp tái sử dụng logic đúng nghiệp vụ, tránh sai sót thủ công.

### 4.3. Tính chỉ báo chiến lược

#### Dùng gì trong code

Trong `TrendRider.calculate_indicators(...)`:

- EMA trend: `close.ewm(...).mean()`.
- ATR: ghép 3 thành phần true range bằng `pd.concat([...], axis=1).max(axis=1)` rồi `rolling(...).mean()`.
- Donchian high: `high.rolling(...).max()`.

#### Vì sao tối ưu

- Các phép rolling/ewm của Pandas chạy theo vector C-level, nhanh hơn đáng kể so với vòng lặp Python thuần.
- Trả indicator dưới dạng `Series` cùng index với dữ liệu gốc nên việc map vào từng bar trong engine rất nhất quán.

### 4.4. Ghép đường vốn danh mục và tái cân bằng

#### Dùng gì trong code

Trong `_combine_equity_curves(...)`:

- Dùng `index.union(...)` để tạo trục thời gian hợp nhất của nhiều leg.
- Canh hàng bằng `reindex(...).ffill().fillna(leg_initial)`.
- Tạo return từng leg bằng `pct_change()`.
- Tổng hợp return danh mục bằng phép nhân trọng số và cộng vector trên từng timestamp.

#### Vì sao tối ưu

- `reindex + ffill` là mẫu xử lý chuẩn khi nhiều tài sản có lịch dữ liệu khác nhau.
- Giữ dữ liệu trong bảng returns giúp xử lý drift/rebalance dễ kiểm soát và minh bạch.
- Chi phí tái cân bằng tính từ turnover được đặt trực tiếp trên chuỗi vốn, nên nhất quán với logic portfolio thực tế.

### 4.5. Tính metrics hiệu năng và rủi ro

#### Dùng gì trong code

Trong `compute_metrics(...)`:

- Chuyển danh sách trade sang mảng NumPy: `pnls`, `pnl_pcts`, `r_multiples`, `bars_held`.
- Tách winners/losers bằng boolean mask trên mảng.
- Drawdown: `np.maximum.accumulate(eq)` rồi `(eq - peak) / peak`.
- Sharpe/Sortino: dùng return từ `equity_curve.pct_change()` và annualize với `np.sqrt(periods_per_year)`.

#### Vì sao tối ưu

- NumPy xử lý mảng PnL nhanh và gọn, đặc biệt khi số trade lớn.
- Pandas mạnh ở phần chuỗi thời gian (returns, spacing index, annualization fallback).
- Kết hợp hai thư viện cho tốc độ tốt mà vẫn giữ code dễ đọc theo nghiệp vụ tài chính.

### 4.6. Monte Carlo trên thứ tự giao dịch

#### Dùng gì trong code

Trong `monte_carlo_simulation(...)`:

- `np.random.permutation(pnls)` để xáo trộn thứ tự giao dịch.
- `np.cumsum(...)` để dựng equity path mỗi kịch bản.
- `np.maximum.accumulate(...)` để tính drawdown path.
- `np.quantile(...)` để lấy phân vị (q05, q25, q50, q75, q95).

#### Vì sao tối ưu

- Đây là bài toán mô phỏng lặp nhiều lần, rất phù hợp với NumPy do chi phí tính toán chủ yếu là toán mảng.
- Việc dùng vector operations giúp giữ runtime tốt khi tăng `n_simulations`.

### 4.7. Reporting và visualization

#### Dùng gì trong code

Trong `quantsystem/reporting/visualization.py`:

- Monthly return: `equity_curve.resample("ME").last().pct_change().dropna()`.
- Rolling Sharpe: `returns.rolling(window).mean()/std()` rồi annualize bằng `np.sqrt(periods)`.
- Làm sạch dữ liệu vẽ: thay `inf` bằng `nan`, `dropna` trước khi plot.

#### Vì sao tối ưu

- `resample`/`rolling` cho kết quả bền vững, không cần tự xử lý từng mốc thời gian.
- Làm sạch NaN/Inf trước khi render giúp biểu đồ ổn định cho các run dài hạn.

## 5. Vì sao phối hợp Pandas + NumPy là lựa chọn tối ưu cho dự án này

1. Mô hình dữ liệu của hệ thống là time-series OHLCV, phù hợp tự nhiên với `DataFrame/Series/DatetimeIndex`.
2. Nghiệp vụ tài chính cần nhiều thống kê mảng, NumPy cho tốc độ và độ ổn định số học tốt.
3. Tầng I/O Parquet, xử lý dữ liệu, metrics và report dùng cùng hệ sinh thái, giảm chi phí chuyển đổi dữ liệu.
4. Cân bằng giữa hiệu năng và khả năng bảo trì: code vẫn đọc được theo ngôn ngữ nghiệp vụ (equity, drawdown, rebalance, monthly).

## 6. Lưu ý tối ưu vận hành tiếp theo

Các điểm sau chưa bắt buộc nhưng nên theo dõi khi khối lượng dữ liệu tăng:

- Hạn chế copy DataFrame không cần thiết trong đường chạy nóng.
- Tránh `sort_index()` lặp lại nhiều lần trên cùng một tập dữ liệu nếu đã đảm bảo đầu vào có thứ tự.
- Với Monte Carlo cỡ rất lớn, có thể cân nhắc `np.random.default_rng()` để kiểm soát RNG tốt hơn trong môi trường song song.
- Theo dõi memory footprint khi hợp nhất nhiều leg portfolio có lịch sử dài.

## 7. Kết luận

Trong QuantSystem, Pandas giải bài toán cấu trúc dữ liệu chuỗi thời gian và biến đổi theo mốc thời gian; NumPy giải bài toán tính toán số học cường độ cao. Việc tách vai trò rõ như hiện tại là phù hợp với đặc thù backtest/portfolio/reporting, vừa hiệu quả vừa dễ mở rộng cho các use case tiếp theo.
