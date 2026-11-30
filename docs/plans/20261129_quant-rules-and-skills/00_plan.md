# Master Plan: Bộ Quant Trading Rules & Skills Chuẩn Ngành (Project-Agnostic & Portable)

- **Task Slug**: `20261129_quant-rules-and-skills`
- **Spec / Nguồn yêu cầu**: Xây dựng bộ **7 Quant Rules** (`.agents/rules/`) và **11 Quant Skills** (`.agents/skills/`) theo chuẩn thực chiến của ngành Quantitative Trading (CTA / Trend-Following / Systematic Trading / Stat-Arb), **độc lập hoàn toàn với codebase hiện tại** để tái sử dụng lâu dài cho mọi hệ thống quant (kể cả khi viết lại hệ thống mới chuẩn hơn về sau, hoặc chuyển sang engine khác như NautilusTrader / QuantConnect / hệ thống tự xây v2).
- **Mục tiêu**: Tạo trọn bộ Rules & Skills mang tính **chuẩn mực ngành, bất biến và khả chuyển 100% (portable)** — không phụ thuộc tên file, tên class, hay cờ CLI của `QuantSystem` — kèm bài test tự động kiểm tra tính hợp lệ, ngân sách context và tính độc lập codebase (Portability Gate).
- **Ràng buộc cốt lõi**:
  - **Zero Repo Coupling (Bắt buộc)**: Tuyệt đối **không** hardcode đường dẫn (`quantsystem/...`, `storage/candles/...`, `run.yaml`), tên class nội bộ (`ThreeLayerRiskEngine`, `RunValidationProtocolUseCase`, `BacktestEngine` cụ thể của repo), hay cờ CLI riêng (`--validation-protocol`, `--data-audit`, `main.py ...`) trong các file Quant Rules & Skills.
  - **Institutional Standard First**: Mô tả mọi nguyên tắc theo **khái niệm định lượng chuẩn & hợp đồng kiến trúc trừu tượng** (*Market Data Store*, *Signal/Forecast Layer*, *Position Sizing & Risk Engine*, *Portfolio Allocator*, *Execution Simulator*, *Live/Paper Execution Gateway*). Khi áp dụng vào một dự án cụ thể, Agent tự khảo sát codebase hiện hành để đối chiếu xem codebase đã đạt chuẩn chưa (thay vì chiều theo thiếu sót của codebase cũ).
  - **Chuẩn Antigravity Customization & Progressive Disclosure**:
    - 100% Quant Rules dùng `trigger: model_decision` (không dùng `always_on`), giới hạn ≤ 100 dòng (≤ 6 KB/file) để giữ sạch ngân sách 20,000 tokens.
    - 100% Quant Skills có `SKILL.md` gọn ≤ 160 dòng; tách template sang `resources/` và bảng công thức/ngưỡng red flags sang `references/`.
  - **Không xung đột hệ thống hiện có**: Không sửa đổi `staged-execution.md`, `plan-orchestrator.md`, `GEMINI.md` hay mã nguồn `quantsystem/`.

---

## 1. Capability Mapping & Gap Analysis (Theo Chuẩn Ngành Quant)

| Lớp chuẩn mực ngành Quant | Thành phần `.agents/` hiện có | Trạng thái (`Reuse` / `New`) | Sản phẩm tạo mới (100% Portable) |
| :--- | :--- | :---: | :--- |
| Quy trình điều phối thực thi | `staged-execution.md`, `plan-orchestrator.md` | `Reuse` | Giữ nguyên; dùng làm hạ tầng điều phối độc lập với lớp chuyên môn Quant. |
| Luật phòng vệ Backtest, Chi phí & Thống kê | *(Chưa có)* | `New` (Rules) | 4 Core Rules: chống look-ahead/leakage, thực tế hóa chi phí/khớp lệnh, kỷ luật thống kê/chống overfitting, độ chính xác tài chính. |
| Luật Dữ liệu, Kiến trúc Strategy & An toàn Live | *(Chưa có)* | `New` (Rules) | 3 Governance Rules: toàn vẹn dữ liệu/UTC, tách biệt 3 lớp Strategy (Forecast / Sizing / Allocation), an toàn Live & Research–Live Parity. |
| Vòng đời 1 — Data, Market Regime & Signal | *(Chưa có)* | `New` (Skills) | `market-data-audit`, `market-regime-analysis`, `signal-and-forecast-engineering`. |
| Vòng đời 2 — Alpha Research & Forensic Audit | *(Chưa có)* | `New` (Skills) | `alpha-hypothesis-design`, `backtest-forensic-audit`, `robustness-and-validation`. |
| Vòng đời 3 — Risk, Portfolio & Performance Review | *(Chưa có)* | `New` (Skills) | `position-sizing-and-risk-engine`, `portfolio-construction-and-correlation`, `tearsheet-diagnostic-review`. |
| Vòng đời 4 — Pre-Live Gate & Live Drift Ops | *(Chưa có)* | `New` (Skills) | `pre-live-readiness-gate`, `live-drift-and-postmortem`. |
| Kiểm chứng Cấu trúc, Ngân sách & Portability | *(Chưa có)* | `New` (Test) | `tests/test_quant_agent_customizations.py` kiểm tra frontmatter, link, kích thước và **cấm rò rỉ tham chiếu repo cũ**. |
| Tài liệu Bản đồ sử dụng & Đóng gói lại sau này | *(Chưa có)* | `New` (Docs) | `docs/quant_rules_and_skills_guide.md` (hướng dẫn tra cứu theo vòng đời + cách copy/đóng gói sang dự án Quant mới). |

---

## 2. Xung Đột Tiềm Ẩn & Quyết Định Thiết Kế

1. **Chống dính chặt codebase hiện tại (Portability-First — Đã chốt theo yêu cầu người dùng)**:
   - Nếu nhúng tên class/CLI của `QuantSystem` vào Rules & Skills, bộ chuẩn sẽ bị trói vào thiết kế cũ và không dùng lại được khi xây hệ thống Quant chuẩn mới.
   - **Phương án chốt**: Mọi Rule & Skill viết **100% độc lập với dự án** (portable), chuẩn hóa theo thuật ngữ và kiến trúc quỹ định lượng chuẩn; có **test tự động cấm xuất hiện tên module/class/CLI đặc thù của `QuantSystem`** bên trong `.agents/rules/quant-*.md` và `.agents/skills/<quant-skill>/`.
   - Khi thực thi một Skill trên bất kỳ dự án nào, bước đầu tiên trong Skill là: *"Tự phát hiện các thành phần tương ứng trong codebase hiện tại (engine, risk layer, data store, CLI/test runner) và đối chiếu khoảng trống (Gap) so với chuẩn ngành"*.
2. **Bảo vệ Context Budget (20,000 tokens Aggregate Rules Budget)**:
   - **Phương án chốt**: Toàn bộ 7 Quant Rules dùng `trigger: model_decision` với `description` song ngữ Việt + Anh giàu từ khóa ngữ nghĩa (không gắn đường dẫn thư mục cố định của dự án cũ).
3. **Progressive Disclosure cho Skills**:
   - **Phương án chốt**: Mỗi `SKILL.md` giữ gọn ≤ 160 dòng, tập trung vào quy trình, nguyên tắc kiểm chứng và đầu ra chuẩn; toàn bộ bảng ngưỡng red flags, công thức chi tiết và template đẩy vào `references/` và `resources/`.
4. **Ngôn ngữ & Thuật ngữ**:
   - **Phương án chốt**: Viết bằng **tiếng Việt** ngắn gọn, chuẩn kỹ thuật, giữ nguyên thuật ngữ Quant quốc tế (look-ahead bias, Walk-Forward Analysis, Purged K-Fold CV, Deflated Sharpe Ratio, Volatility Targeting, HRP, Implementation Shortfall, Research–Live Parity...); YAML `description` kết hợp từ khóa Việt + Anh để nhận diện chính xác trong mọi prompt.
5. **Độ phủ đa thị trường (Asset-Class Aware)**:
   - **Phương án chốt**: Các công thức và ngưỡng trong Rules/Skills phân biệt rõ theo lớp tài sản (Crypto 24/7 — 365 ngày & funding rate; Equities/ETF — 252 ngày, split/dividend adjustment, survivorship bias; Futures/FX — contract roll, margin, swap/carry) để dùng chung cho mọi dự án Quant về sau.

---

## 3. Phân Rã Theo Stage (Mỗi Stage = 1 Phiên Chat hoặc 1 Subagent)

### Stage 1: Core Quant Rules — Đợt 1 (4 Rules Chống Sai Lệch Cốt Lõi)
- **Mục tiêu**: Tạo 4 Rules phòng vệ bất biến chuẩn ngành cho nghiên cứu định lượng, backtest, mô hình chi phí và tính toán tài chính (100% project-agnostic).
- **Files in Scope** *(4 files mới)*:
  - `.agents/rules/quant-no-lookahead-and-leakage.md`
  - `.agents/rules/quant-realistic-execution-and-costs.md`
  - `.agents/rules/quant-statistical-rigor.md`
  - `.agents/rules/quant-numerical-and-financial-integrity.md`
- **Public Contracts / Chuẩn áp dụng**:
  - YAML frontmatter: `trigger: model_decision` + `description` song ngữ theo khái niệm chuyên môn (không hardcode path/class repo).
  - Độ dài ≤ 100 dòng (≤ 6 KB/file), cấu trúc thống nhất: `Phạm vi áp dụng` → `Quy tắc bắt buộc (MUST / NEVER)` → `Kiểm chứng nhanh`.
- **Exit Gate**: Đủ 4 file chuẩn frontmatter, ≤ 100 dòng, 0 tham chiếu repo-specific, tạo `handoff_stage_01.md` + cập nhật `progress.md`.

### Stage 2: Core Research & Audit Skills — Đợt 1 (3 Skills Sống Còn)
- **Mục tiêu**: Xây dựng 3 Skills cốt lõi của quy trình nghiên cứu & kiểm định chiến lược chuẩn quỹ (Alpha Spec, Forensic Audit, Robustness & Validation), hoàn toàn độc lập engine.
- **Files in Scope** *(3 thư mục skill = 6 files mới)*:
  - `.agents/skills/alpha-hypothesis-design/SKILL.md`
  - `.agents/skills/alpha-hypothesis-design/resources/research_spec_template.md`
  - `.agents/skills/backtest-forensic-audit/SKILL.md`
  - `.agents/skills/backtest-forensic-audit/references/red_flags_checklist.md`
  - `.agents/skills/robustness-and-validation/SKILL.md`
  - `.agents/skills/robustness-and-validation/references/validation_thresholds.md`
- **Phụ thuộc đầu vào**: `handoff_stage_01.md`.
- **Exit Gate**: Đủ 3 `SKILL.md` (≤ 160 dòng/file) + 3 `resources/`/`references/`, relative links hợp lệ, 0 tham chiếu repo-specific, tạo `handoff_stage_02.md` + cập nhật `progress.md`.

### Stage 3: Governance Rules & Portfolio/Risk Skills — Đợt 2
- **Mục tiêu**: Hoàn thiện 3 Rules về dữ liệu/kiến trúc/an toàn live và 3 Skills chuẩn quỹ về Position Sizing, Portfolio Construction và chẩn đoán Tearsheet.
- **Files in Scope** *(3 rules + 3 thư mục skill = 8 files mới)*:
  - `.agents/rules/quant-data-time-integrity.md`
  - `.agents/rules/quant-strategy-separation.md`
  - `.agents/rules/quant-live-safety-and-parity.md`
  - `.agents/skills/position-sizing-and-risk-engine/SKILL.md`
  - `.agents/skills/position-sizing-and-risk-engine/references/sizing_models.md`
  - `.agents/skills/portfolio-construction-and-correlation/SKILL.md`
  - `.agents/skills/tearsheet-diagnostic-review/SKILL.md`
  - `.agents/skills/tearsheet-diagnostic-review/references/metric_benchmarks.md`
- **Phụ thuộc đầu vào**: `handoff_stage_02.md`.
- **Exit Gate**: Đủ 3 rules (≤ 100 dòng) + 3 skills (≤ 160 dòng/`SKILL.md`) + 2 `references/`, 0 tham chiếu repo-specific, tạo `handoff_stage_03.md` + cập nhật `progress.md`.

### Stage 4: Data, Regime, Signal & Live Operations Skills — Đợt 3
- **Mục tiêu**: Hoàn thiện 5 Skills còn lại để khép kín toàn bộ vòng đời hệ thống Quant (Data Audit, Regime Analysis, Signal Engineering, Pre-Live Readiness Gate, Live Drift & Postmortem).
- **Files in Scope** *(5 thư mục skill = 7 files mới)*:
  - `.agents/skills/market-data-audit/SKILL.md`
  - `.agents/skills/market-regime-analysis/SKILL.md`
  - `.agents/skills/signal-and-forecast-engineering/SKILL.md`
  - `.agents/skills/pre-live-readiness-gate/SKILL.md`
  - `.agents/skills/pre-live-readiness-gate/resources/go_no_go_checklist.md`
  - `.agents/skills/live-drift-and-postmortem/SKILL.md`
  - `.agents/skills/live-drift-and-postmortem/resources/postmortem_template.md`
- **Phụ thuộc đầu vào**: `handoff_stage_03.md`.
- **Exit Gate**: Đủ 5 `SKILL.md` (≤ 160 dòng/file) + 2 `resources/`, relative links hợp lệ, 0 tham chiếu repo-specific, tạo `handoff_stage_04.md` + cập nhật `progress.md`.

### Stage T: Verification, Budget & Portability Testing (Phiên Test riêng)
- **Mục tiêu**: Viết bộ unit test tự động xác thực toàn bộ 7 Quant Rules và 11 Quant Skills về định dạng chuẩn Antigravity, ngân sách kích thước, tính hợp lệ của liên kết nội bộ và **Portability Gate (0 rò rỉ tham chiếu repo cụ thể)**; đảm bảo 0 regression với test suite hiện có.
- **Files in Scope**: `tests/test_quant_agent_customizations.py`
- **Acceptance Criteria**:
  1. 7/7 file `.agents/rules/quant-*.md` có YAML frontmatter hợp lệ (`trigger: model_decision`, `description` không rỗng), ≤ 8 KB/file, ≤ 100 dòng/file.
  2. 11/11 Quant Skills có `SKILL.md` hợp lệ (`name` khớp tên thư mục, `description` không rỗng, ≤ 16 KB/file, ≤ 160 dòng/file).
  3. 100% relative Markdown links (`./resources/...`, `./references/...`) trong mọi `SKILL.md` trỏ tới file thực sự tồn tại.
  4. **Portability Assertion (Zero Repo Coupling)**: Không có bất kỳ file nào trong 7 Rules & 11 Skills (kể cả `resources/` và `references/`) chứa tên riêng của dự án hiện tại (`quantsystem`, `ThreeLayerRiskEngine`, `RunValidationProtocolUseCase`, `backtest_cli.py`, `--validation-protocol`, `run_portfolio_trendfollowing_research.yaml`, `storage/candles/`).
  5. Báo cáo tổng dung lượng Rules & Skill metadata xác nhận an toàn dưới ngưỡng 20,000-token budget.
  6. Toàn bộ `unittest discover` + `compileall` đều `PASS`.
- **Exit Gate**: Toàn bộ `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v` và `compileall` pass + bảng kết quả chi tiết trong `handoff_stage_test.md` + cập nhật `progress.md`.

### Stage D: Review & Documentation (Phiên Review & Tài liệu riêng)
- **Mục tiêu**: Review chéo chất lượng chuyên môn định lượng (công thức tài chính, ngưỡng cảnh báo, độ phủ đa thị trường, tính khả chuyển) và viết tài liệu hướng dẫn sử dụng & hướng dẫn mang bộ Rules/Skills sang dự án Quant mới (hoặc đóng gói thành Antigravity Plugin sau này).
- **Files in Scope**: `docs/quant_rules_and_skills_guide.md` (`New`)
- **Exit Gate**: Checklist review chuyên môn & portability đạt `READY TO COMMIT` + `handoff_stage_docs.md` + đánh dấu `DONE` toàn bộ `progress.md`.
