# Báo cáo Audit Hệ Thống Backtest (Toàn Diện)

Ngày đánh giá: 2026-04-06  
Phạm vi: kiến trúc clean architecture, engine backtest, modeling chi phí giao dịch, quản trị dữ liệu, chiến lược, portfolio, reporting, khả năng mở rộng dữ liệu.

## 1) Kết luận điều hành

Hệ thống hiện tại đã vượt mức prototype và ở ngưỡng production nội bộ tốt cho nghiên cứu định lượng cá nhân/nhóm nhỏ. Tuy nhiên, để đạt chuẩn enterprise/institutional cho backtest nghiêm ngặt, hệ thống vẫn còn các khoảng trống trọng yếu về mô hình khớp lệnh, giả định thực thi, kiểm soát bias và mở rộng dữ liệu quy mô cực lớn.

Đánh giá tổng quát: **7.4/10**

- Điểm mạnh lớn: kiến trúc phân lớp rõ ràng, luồng chạy config-driven, data lifecycle có audit/clean/prune, reporting đã khá phong phú.
- Rủi ro chính: thiên lệch do giả định khớp lệnh theo close bar, mô hình phí/slippage còn tĩnh, một số metric annualization chưa chặt chẽ theo timeframe, portfolio chưa mô hình hóa capital coupling/rebalancing nâng cao.
- Kết luận chiến lược: thiết kế strategy framework là đúng hướng, nhưng cần thêm guardrail để chống lookahead/data leakage ở cấp framework thay vì trông chờ từng strategy tự tuân thủ.

## 2) Chấm điểm theo trục năng lực

- Kiến trúc tổng thể: 8.5/10
- Engine mô phỏng giao dịch: 7.0/10
- Kiểm soát bias (lookahead/survivorship/leakage): 6.5/10
- Kỹ nghệ dữ liệu và quản trị: 8.0/10
- Báo cáo và phân tích: 7.5/10
- Độ thực tế mô phỏng danh mục: 6.8/10
- Khả năng mở rộng dữ liệu cực lớn: 5.5/10

## 3) Điểm mạnh đã đạt chuẩn tốt

1. Kiến trúc phân tầng rõ ràng
- Use case tách khỏi adapter hạ tầng; strategy registry rõ ràng; CLI chỉ orchestration.
- Dễ thay provider dữ liệu/adapter thực thi mà không phá domain core.

2. Data lifecycle vận hành tốt cho thực tế
- Có status/audit/clean duplicate/prune dữ liệu derived từ 1m.
- Có incremental fetch windows (head/tail) giúp update dữ liệu theo năm hiệu quả.

3. Chi phí giao dịch đã được tích hợp ở cả entry và exit
- Có commission và slippage ở engine, đủ tốt cho baseline research.

4. Reporting đã vượt mức cơ bản
- Có metrics, trade-level details, monthly/yearly summary.

## 4) Phát hiện chi tiết theo mức độ nghiêm trọng

### Mức nghiêm trọng cao nhất

1. Mô hình thực thi cùng bar với giá close có thể tạo thiên lệch lạc quan
- Hiện trạng: signal được tạo tại bar i và position mở/đóng ngay theo close của bar i.
- Tác động: nếu logic chiến lược sử dụng thông tin close hiện tại để quyết định và fill ngay chính close đó, kết quả có thể lạc quan hơn thực tế (trừ khi giả định rõ ràng là Market-On-Close và thực thi chắc chắn).
- Bằng chứng:
  - Engine loop và xử lý signal: `quantsystem/domain/services/backtest_engine.py`
  - Fill từ `bar["close"]` trong `_process_signal` và `_open_position`.
- Khuyến nghị bắt buộc:
  - Thêm execution mode: `next_bar_open`, `next_bar_vwap`, `on_close` (explicit).
  - Mặc định chuyển sang `next_bar_open` cho nghiên cứu chống lookahead.
  - Log rõ `signal_time` vs `fill_time` để audit.

### Mức cao

1. `max_positions` có trong config/request nhưng engine single-asset không thực thi đa vị thế
- Hiện trạng: cấu hình có `max_positions`, nhưng engine chỉ giữ một `self.position`.
- Tác động: người dùng có thể hiểu nhầm rằng đã có multi-position risk control.
- Khuyến nghị:
  - Hoặc bỏ `max_positions` khỏi single-engine API.
  - Hoặc refactor engine sang danh sách position + policy quản trị số vị thế.

2. Mô hình stop-loss/take-profit chưa mô phỏng gap/slippage phi tuyến theo thanh khoản
- Hiện trạng: khi chạm stop/tp thì close ở mức stop/tp rồi áp thêm slippage tĩnh.
- Tác động: chưa phản ánh đầy đủ trượt giá khi gap mạnh, tin tức, thanh khoản thấp.
- Khuyến nghị:
  - Bổ sung model gap-aware: fill tại open bar kế tiếp khi vượt stop qua gap.
  - Slippage model theo volatility/ADV/spread thay vì hằng số.

3. Annualization metrics đang dùng hằng số 252 và công thức calmar tuyến tính
- Hiện trạng: Sharpe annualize bằng `sqrt(252)`; Calmar dùng `total_return * (periods_per_year / len(equity_curve))`.
- Tác động: sai lệch cho intraday timeframe; calmar có thể méo khi chuỗi dài/ngắn.
- Khuyến nghị:
  - Suy ra `periods_per_year` theo timeframe thực tế.
  - Annual return dùng CAGR: `(final/initial)^(periods_per_year/n_periods)-1`.

4. Dữ liệu giá từ yfinance để `auto_adjust=False`
- Hiện trạng: không auto-adjust splits/dividends.
- Tác động: backtest dài hạn trên equities có thể méo tín hiệu và PnL sau các corporate actions.
- Khuyến nghị:
  - Cho phép cấu hình `adjustment_mode` (`raw`, `split_adjusted`, `total_return_approx`).
  - Tối thiểu cảnh báo rõ trong report metadata.

### Mức trung bình

1. Guardrail chống lookahead phụ thuộc vào từng strategy, chưa cưỡng chế ở framework
- Hiện trạng: một số legacy strategy đã `shift(1)` tốt, nhưng một số strategy dùng current-bar indicator trực tiếp.
- Tác động: khó đảm bảo consistency khi thêm strategy mới.
- Khuyến nghị:
  - Chuẩn hóa contract: strategy trả `signal_for_next_bar` hoặc framework tự dịch `idx` sang dữ liệu đến `idx-1` theo execution mode.
  - Thêm test harness phát hiện leakage (so sánh full-vector vs rolling incremental).

2. Portfolio backtest hiện là tổng hợp các single-run độc lập theo weight
- Hiện trạng: capital tách cứng theo leg, không có rebalancing động, không có netting margin/correlation-aware drawdown.
- Tác động: phù hợp baseline allocation, chưa đủ cho mô phỏng quỹ đa tài sản chuyên sâu.
- Khuyến nghị:
  - Bổ sung engine portfolio thống nhất sổ cái (shared cash, exposures, rebalance schedule, turnover costs).

3. Chưa có test suite tự động cho bias/risk regression
- Hiện trạng: chưa thấy bộ test chuẩn cho engine/data/metrics.
- Tác động: dễ phát sinh regression khi refactor lớn.
- Khuyến nghị:
  - Tạo test tối thiểu: execution timing, commission/slippage accounting, stop-gap behavior, duplicate data handling.

### Mức thấp

1. Chưa mô hình hóa microstructure chi tiết
- Chưa có bid-ask spread thực tế, queue priority, partial fills, market impact.
- Đây là chấp nhận được cho tầng research hiện tại, nhưng cần nếu tiến tới HFT/live institutional.

2. Chưa có cơ chế anti-survivorship/data-vintage đầy đủ
- Với universe rộng và lịch sử dài, cần thêm snapshot constituent theo thời gian, delisted assets, point-in-time fundamentals.

## 5) Đánh giá riêng các câu hỏi trọng tâm

1. Có nhìn trước tương lai (lookahead) không?
- **Không có lỗi lookahead hiển nhiên kiểu index sai chiều trong engine core**, nhưng có **rủi ro lookahead thực thi** do signal và fill cùng close bar nếu không xác định rõ execution convention.
- Kết luận: mức rủi ro **trung bình-cao** nếu dùng kết quả để ra quyết định vốn lớn.

2. Commission/slippage đã tích hợp ổn chưa?
- Đã có và đúng chiều cơ bản (entry + exit), đủ cho baseline.
- Chưa đủ realism cho institutional: cần slippage động theo regime thanh khoản/biến động và gap-aware stop fill.

3. Thiết kế chiến lược đã ổn chưa?
- Khung `BaseStrategy` + registry là ổn và mở rộng tốt.
- Cần chuẩn hóa thêm contract chống leakage và bộ test bắt buộc cho strategy mới.

4. Hệ thống có đủ để phân tích/giữ dữ liệu quy mô “toàn nhân loại trading” không?
- **Chưa**. Kiến trúc lưu trữ hiện tại là local parquet partition theo năm, rất phù hợp research thực dụng nhưng chưa phải data platform quy mô toàn cầu đa nguồn petabyte.
- Để tiến tới mức đó cần: object store phân tán, catalog/metadata service, compute distributed, lineage/versioning point-in-time.

## 6) Lộ trình nâng cấp đề xuất

### P0 (1-2 tuần)

1. Thêm execution mode chuẩn (`next_bar_open` mặc định) và audit signal/fill timestamps.
2. Sửa annualization metrics theo timeframe + CAGR.
3. Cảnh báo dữ liệu corporate actions (`auto_adjust` policy rõ trong config/report).
4. Viết test regression cho commission/slippage, stop-gap, lookahead harness.

### P1 (2-4 tuần)

1. Slippage model động (volatility/volume bucket).
2. Portfolio engine shared cash + rebalance định kỳ + turnover costs.
3. Strategy certification checklist trước khi đưa vào registry.

### P2 (1-3 tháng)

1. Data platform nâng cấp: object storage + table format (Iceberg/Delta) + metadata catalog.
2. Point-in-time dataset governance (survivorship-free universe snapshots).
3. Walk-forward optimization, Monte Carlo path resampling, stress test regime shifts.

## 7) Kết luận cuối

Hệ thống hiện tại **được thiết kế đúng hướng và đủ mạnh cho giai đoạn research/production nhẹ**, nhưng **chưa đạt chuẩn institutional đầy đủ** cho backtest ra quyết định vốn lớn nếu chưa xử lý triệt để execution realism và anti-bias guardrails.

Nếu mục tiêu là “không phải code lại sau này”, kiến trúc nền hiện tại là nền móng tốt. Cần ưu tiên hoàn thành P0/P1 để biến hệ thống từ “kỹ thuật tốt” thành “nền tảng backtest đáng tin cậy”.
