# GEMINI.md — Ngữ Cảnh Toàn Cục Dự Án QuantSystem

## 1. Tổng Quan Dự Án & Tech Stack

**QuantSystem** là nền tảng nghiên cứu định lượng, backtest đơn tài sản, backtest danh mục đa leg, phân tích tương quan, paper trading và live decision cycle (mặc định `dry_run: true`) được xây dựng theo **Clean Architecture**.

- **Ngôn ngữ & Runtime**: Python 3.12 (môi trường ảo tại `.venv/`, quản lý phụ thuộc qua `requirements.txt`).
- **Tính toán & Xử lý dữ liệu**: `pandas` (>=2.0), `numpy` (>=1.24), `python-dateutil`.
- **Lưu trữ dữ liệu**: `pyarrow` (>=14.0) — dữ liệu OHLCV dạng Parquet phân vùng theo năm tại `storage/candles/<SYMBOL>/<TIMEFRAME>/<YEAR>.parquet` kèm `metadata.json`.
- **Cấu hình**: `PyYAML` (`run.yaml`, `run_portfolio_trendfollowing_research.yaml`), `python-dotenv`.
- **Nguồn dữ liệu ngoài**: `yfinance`, `ccxt`.
- **Trực quan hóa & Báo cáo**: `matplotlib`, `seaborn`, `plotly`, `tabulate` (tùy chọn `pyfolio-reloaded`, `empyrical-reloaded`).
- **Kiểm thử**: `unittest` (standard library) tại thư mục `tests/`.

## 2. Kiến Trúc Tổng Quan (`quantsystem/`)

Hệ thống tách tầng nghiêm ngặt theo hướng phụ thuộc:
`interfaces -> application -> domain` và `infrastructure -> application -> domain`.

- `main.py`: Điểm khởi chạy duy nhất, ủy quyền cho `quantsystem.interfaces.cli.run_cli`.
- `quantsystem/domain/`:
  - `entities/`: `Candle`/`Timeframe`, `Order`, `Position`, `Signal`, `TradeRecord`.
  - `services/`: `BacktestEngine`, `BacktestResult`, `performance_metrics`, `monte_carlo`, `correlation_analysis`, `reporting`.
- `quantsystem/application/`:
  - `ports/`: `MarketDataPort`, `ExecutionPort` (`ExecutionIntent`, `ExecutionReceipt`).
  - `use_cases/`: `RunBacktestUseCase`, `RunPortfolioBacktestUseCase`, `RunPaperTradingUseCase`, `RunLiveTradingUseCase`, `RunCorrelationAnalysisUseCase`, `SyncMarketDataUseCase`.
- `quantsystem/infrastructure/`:
  - `market_data/`: `parquet_feed.py`, `yfinance_fetcher.py`.
  - `execution/`: `paper_execution.py`, `live_execution.py`.
  - `strategy/`: `registry_adapter.py`.
- `quantsystem/interfaces/cli/`: `backtest_cli.py` (CLI runner, nạp YAML config, ghi output vào `results/`).
- `quantsystem/strategy/`: Hệ plugin chiến lược 1 tầng (`BaseStrategy`, `StrategyRegistry`, `builtin/`, `legacy/`).
- `quantsystem/reporting/`: Hệ plugin báo cáo 1 tầng (`BaseReport`, `ReportContext`, `ReportRegistry`, `reports/`, `helpers/`, `visualization.py`).
- `quantsystem/config/`: `settings.py` (`BacktestConfig`, `TradingMode`), `runtime.py`, `config.yaml`.

## 3. Quy Tắc Giao Tiếp & Làm Việc

- **Ngôn ngữ**: Luôn trả lời bằng **tiếng Việt** rõ ràng, ngắn gọn, đi thẳng vào trọng tâm; giữ nguyên thuật ngữ kỹ thuật chuẩn (Clean Architecture, look-ahead bias, drawdown, Sharpe, dataclass, port/adapter...).
- **Chất lượng code**: Ưu tiên code **production-ready**, đầy đủ type hints, xử lý edge cases (dữ liệu rỗng, `NaN`, chia cho 0, múi giờ UTC, chống look-ahead bias).
- **Kế hoạch rõ ràng**: Với thay đổi chạm nhiều tầng hoặc thay đổi hợp đồng dữ liệu/báo cáo, tóm tắt ngắn gọn tác động trước khi sửa.
- **Xác minh thực tế**: Sau khi sửa code, luôn chạy test liên quan để kiểm chứng trước khi kết luận.

## 4. Các Lệnh Chuẩn Của Dự Án

### Cài đặt môi trường
```powershell
pip install -r requirements.txt
```

### Kiểm thử & Kiểm tra cú pháp (Test & Lint)
```powershell
# Chạy toàn bộ unit tests
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v

# Chạy một file test cụ thể
.\.venv\Scripts\python.exe -m unittest tests.test_backtest_engine_execution -v

# Kiểm tra biên dịch cú pháp toàn bộ source code
.\.venv\Scripts\python.exe -m compileall -q main.py quantsystem tests
```

*(Lưu ý: Hiện `.venv` chưa cài `ruff`/`mypy`/`pytest`; nếu bổ sung về sau, dùng `ruff check quantsystem tests` và `mypy quantsystem`.)*

### Chạy ứng dụng (CLI)
```powershell
# Chạy backtest mặc định theo run.yaml
python main.py --config run.yaml

# Liệt kê strategy và report đang đăng ký
python main.py --list-strategies
python main.py --list-reports

# Chạy single / portfolio / paper / live (dry-run)
python main.py --config run.yaml --strategy trend_rider --symbol BTCUSD --timeframe 1d
python main.py --config run_portfolio_trendfollowing_research.yaml --mode portfolio
python main.py --config run.yaml --mode paper --strategy trend_rider --symbol BTCUSD --timeframe 1d
python main.py --config run.yaml --mode live --strategy trend_rider --symbol BTCUSD --timeframe 1d --live-lookback 800

# Vận hành & kiểm toán dữ liệu
python main.py --data-status
python main.py --data-audit
python main.py --data-clean-duplicates
python main.py --data-prune-derived-from-1m
```

## 5. Vùng Cấm / Hạn Chế Sửa Đổi

1. **`storage/candles/`**: Kho dữ liệu OHLCV Parquet và `metadata.json`. **Không** chỉnh sửa, xóa hay ghi đè thủ công; chỉ thao tác qua các lệnh CLI `--fetch-yf` / `--data-*` hoặc `SyncMarketDataUseCase`.
2. **`.env*` và thông tin xác thực**: Tuyệt đối không đọc, in ra log hoặc commit API key/secret của sàn giao dịch (`ccxt`/broker).
3. **`quantsystem/infrastructure/execution/live_execution.py` & cấu hình `live.dry_run`**: Luôn giữ cơ chế an toàn `dry_run: true` mặc định. Không tự ý kích hoạt đặt lệnh thật nếu chưa có xác nhận rõ ràng từ người dùng.
4. **`quantsystem/strategy/legacy/` và `quantsystem/config/config.yaml`**: Thành phần legacy; tránh sửa đổi trừ khi có yêu cầu bảo trì hoặc migrate tường minh.
5. **Cấu hình nghiên cứu (`run.yaml`, `run_portfolio_trendfollowing_research.yaml`)**: Không tự ý ghi đè tham số nghiên cứu của người dùng khi không được yêu cầu.
6. **File lưu trữ/đầu ra lớn (`results/`, `all_code.txt`, `all_code_final_v3.txt`, `compositecode.md`)**: Không đưa vào ngữ cảnh xử lý hay chỉnh sửa trực tiếp.

## 6. Quy Trình Triển Khai Theo Stage (2 Chế Độ Song Song)

Với mọi tác vụ trung bình hoặc lớn (chạm ≥ 2 tầng kiến trúc, thêm feature/chiến lược mới, refactor lớn, hoặc gồm đủ Plan + Code + Test + Tài liệu), dự án hỗ trợ **2 chế độ thực thi song song** dùng chung hạ tầng trạng thái tại `docs/plans/<task-slug>/` (`00_plan.md`, `progress.md`, `handoff_stage_XX.md`):

- **Chế độ 1 — Multi-Session thủ công (Mặc định — `staged-task-execution`)**:
  - Mỗi phiên chat chỉ thực hiện **ĐÚNG 1 Stage** rồi **DỪNG LẠI** và cung cấp sẵn prompt ngắn để người dùng mở phiên mới cho Stage tiếp theo (không tự ý gộp Plan + Code + Test + Docs trong cùng 1 phiên, trừ khi người dùng yêu cầu tường minh).
  - Đọc skill `staged-task-execution` (`.agents/skills/staged-task-execution/SKILL.md`) trước khi bắt đầu hoặc tiếp tục bất kỳ Stage nào.
- **Chế độ 2 — Agent Chủ điều phối Subagent (`plan-orchestrator`, kích hoạt theo yêu cầu người dùng)**:
  - Người dùng làm việc trong **1 phiên duy nhất** với **Agent Chủ mỏng (Thin Orchestrator)**; Agent Chủ không tự đọc/sửa code nặng mà giao từng Stage cho 1 Subagent độc lập ngữ cảnh, ép báo cáo nén ≤ 20 dòng và ghi chi tiết vào `handoff_stage_XX.md`.
  - Đọc skill `plan-orchestrator` (`.agents/skills/plan-orchestrator/SKILL.md`) khi người dùng yêu cầu chạy Plan bằng Agent Chủ / Subagent.
- **Tách rạch ròi vai trò các Stage (áp dụng cho cả 2 chế độ)**:
  1. `Stage 0 (Plan)`: Khảo sát mã nguồn, lập kế hoạch chi tiết & chia nhỏ Stage (chỉ đọc, chưa sửa code).
  2. `Stage 1..N (Code)`: Triển khai từng lát cắt code nhỏ, liền mạch theo tầng (ví dụ: Domain/Config riêng, Strategy/UseCase/CLI riêng).
  3. `Stage T (Test & Verify)`: Viết unit test nghiệm thu, chạy full test suite và chạy thử thực nghiệm.
  4. `Stage D (Docs & Review)`: Review kiến trúc/bug và cập nhật tài liệu kỹ thuật/hướng dẫn.
