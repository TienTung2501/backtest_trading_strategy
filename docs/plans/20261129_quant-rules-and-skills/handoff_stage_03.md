# Handoff — Stage 3: Governance Rules (3) & Portfolio/Risk Skills (3) — Đợt 2

> File bàn giao gọn ≤ 150 dòng cho Stage 4.

## 1. Tóm Tắt Đã Hoàn Thành
- Đã hoàn thiện trọn bộ **3 Governance Rules** (khép kín đủ 7/7 Quant Rules theo Master Plan) và **3 Portfolio/Risk/Diagnostic Skills** theo chuẩn quỹ định lượng thực chiến (Institutional Quant Standard), 100% **Project-Agnostic / Zero Repo Coupling**, áp dụng **Progressive Disclosure** và phủ đa lớp tài sản (*Crypto 24/7*, *Equities/ETF*, *Futures/FX*):
  1. **`.agents/rules/quant-data-time-integrity.md`**: Chuẩn hóa UTC tăng nghiêm ngặt & bar-open/bar-close semantics, HTF resampling & causal multi-calendar alignment (cấm `bfill`/nội suy/khớp lệnh lúc thị trường đóng), bất biến OHLCV & quarantine bất thường, quy tắc điều chỉnh theo lớp tài sản (split/dividend, futures back-adjusted vs unadjusted roll, spot/perp + mark price + funding) và immutable raw data lineage.
  2. **`.agents/rules/quant-strategy-separation.md`**: Tách bạch 4 lớp độc lập (*Signal/Forecast*, *Position Sizing & Risk Engine*, *Portfolio Allocation*, *Execution Layer* theo target-to-actual delta), tính xác định (deterministic) + tiêm phụ thuộc, quyền veto/clip độc lập của Risk Engine và kỷ luật kiểm định tách lớp (Ablation Discipline).
  3. **`.agents/rules/quant-live-safety-and-parity.md`**: Research–Live Parity (dùng chung mã nguồn + golden parity test), mặc định `dry_run`/`paper` & API đặc quyền tối thiểu (cấm quyền rút tiền, cấm log secret), Pre-Trade Risk Controls độc lập (fat-finger, đòn bẩy, price collar, rate limit, stale-data guard), `client_order_id` lũy đẳng, đối soát trạng thái từ sàn (source of truth), fail-closed kill-switch và giám sát Implementation Shortfall / Drift.
  4. **`position-sizing-and-risk-engine`** (`SKILL.md` + `references/sizing_models.md`): Bước 0 Self-Discovery & Gap Check; ước lượng biến động nhân quả (EWMA blend + `vol_floor` + annualization theo lớp tài sản); Volatility Targeting, ATR/Chandelier Stop, Fractional Kelly ($\le 0.25\text{–}0.5\times$), Position Inertia/Rebalance Buffer; Động cơ rủi ro 3 tầng (Trade/Instrument, Strategy/Smooth DD Throttle, Account/Portfolio Hard Circuit Breaker) và Ablation + Stress Test.
  5. **`portfolio-construction-and-correlation`** (`SKILL.md`): Bước 0 Self-Discovery & Gap Check; đồng bộ lợi nhuận đa múi giờ (multi-day returns chống Epps effect), hiệp phương sai nhân quả có shrinkage, tách Normal vs Tail/Stress Correlation; phân bổ Inverse-Vol / Handcrafted Grouping / Risk Parity (ERC) / HRP (thận trọng MVO); IDM có trần an toàn, kiểm toán tập trung rủi ro (MCR, PCA/ENB), chính sách rebalancing và Correlation Breakdown Stress Test.
  6. **`tearsheet-diagnostic-review`** (`SKILL.md` + `references/metric_benchmarks.md`): Bước 0 Self-Discovery & Gap Check; kiểm tra cổng pháp y & ngữ cảnh mẫu Net/Benchmark; chẩn đoán 5 trụ cột (Return & Alpha/Beta, MTM DD & Underwater Duration, Trade Distribution & Skew/Kurtosis/Tail Ratio, Cost Drag & Turnover, Temporal/Asset/Regime Attribution); bảng 8 Bệnh lý Đường cong Vốn và bản đồ hành động theo đúng lớp kiến trúc.

## 2. Danh Sách File Đã Tạo / Sửa
| File | Trạng thái | Số dòng | Kích thước | Kiểm chứng |
| :--- | :---: | :---: | :---: | :--- |
| `.agents/rules/quant-data-time-integrity.md` | `New` | 41 | 5,143 B | Frontmatter OK (`model_decision`), ≤ 100L & ≤ 6KB, 0 repo refs |
| `.agents/rules/quant-strategy-separation.md` | `New` | 39 | 4,481 B | Frontmatter OK (`model_decision`), ≤ 100L & ≤ 6KB, 0 repo refs |
| `.agents/rules/quant-live-safety-and-parity.md` | `New` | 40 | 4,605 B | Frontmatter OK (`model_decision`), ≤ 100L & ≤ 6KB, 0 repo refs |
| `.agents/skills/position-sizing-and-risk-engine/SKILL.md` | `New` | 67 | 9,085 B | Frontmatter OK, Self-Discovery OK, 2 rel links OK, 0 repo refs |
| `.agents/skills/position-sizing-and-risk-engine/references/sizing_models.md` | `New` | 74 | 7,248 B | 0 repo refs |
| `.agents/skills/portfolio-construction-and-correlation/SKILL.md` | `New` | 71 | 9,839 B | Frontmatter OK, Self-Discovery OK, 0 broken links, 0 repo refs |
| `.agents/skills/tearsheet-diagnostic-review/SKILL.md` | `New` | 65 | 8,757 B | Frontmatter OK, Self-Discovery OK, 3 rel links OK, 0 repo refs |
| `.agents/skills/tearsheet-diagnostic-review/references/metric_benchmarks.md` | `New` | 52 | 6,765 B | 0 repo refs |
| `docs/plans/20261129_quant-rules-and-skills/progress.md` | `Modified` | — | — | Đánh dấu Stage 3 = `DONE` |
| `docs/plans/20261129_quant-rules-and-skills/handoff_stage_03.md` | `New` | — | — | Handoff Stage 3 |

## 3. Contracts & Điểm Nối Cho Stage 4 (Data, Regime, Signal & Live Ops Skills — Đợt 3)
- **Tổng tiến độ chuẩn hóa hiện có**: Đủ **7/7 Quant Rules** và **6/11 Quant Skills**.
- **Điểm nối bắt buộc sang 5 Skills của Stage 4**:
  - `market-data-audit` phải triển khai quy trình kiểm toán cụ thể hóa `quant-data-time-integrity.md` (UTC, monotonicity, OHLCV invariants, HTF/causal alignment, corporate actions/roll/funding).
  - `market-regime-analysis` & `signal-and-forecast-engineering` nối tiếp `quant-strategy-separation.md` (tạo forecast không thứ nguyên bị chặn biên, chuẩn hóa đầu vào cho `position-sizing-and-risk-engine`, chống look-ahead khi gán nhãn regime).
  - `pre-live-readiness-gate` (`+ resources/go_no_go_checklist.md`) và `live-drift-and-postmortem` (`+ resources/postmortem_template.md`) cụ thể hóa `quant-live-safety-and-parity.md` và đón tiếp đầu ra từ `robustness-and-validation`, `portfolio-construction-and-correlation`, `tearsheet-diagnostic-review`.
  - Cả 5 Skills Stage 4 **MUST** tiếp tục giữ đúng chuẩn: `SKILL.md` ≤ 160 dòng & ≤ 16 KB, Bước 0 `Self-Discovery & Gap Check`, YAML frontmatter song ngữ Việt + Anh, relative links `./resources/...`, đa lớp tài sản và **0 từ khóa repo-specific**.

## 4. Kết Quả Kiểm Chứng (Exit Gate)
- `compileall`: `N/A` (không sửa mã Python).
- `unittest`: `N/A` (unit test tổng xác thực toàn bộ 7 Rules & 11 Skills được viết ở Stage T).
- **Automated Validation (Python)**: `PASS` 8/8 files — 3/3 Rules có YAML frontmatter `trigger: model_decision` + `description` song ngữ, số dòng 39–41 (≤ 100), dung lượng 4,481–5,143 B (≤ 6,144 B); 3/3 `SKILL.md` có `name` khớp tên thư mục + `description` song ngữ, số dòng 65–71 (≤ 160), dung lượng 8,757–9,839 B (≤ 16,384 B), 3/3 có Self-Discovery, 5/5 relative links tồn tại thực tế; 0/16 từ khóa repo-specific cấm trên toàn bộ 8 file.
- **Portability Litmus Test**: 4/4 tiêu chí đạt (*Copy-Paste*, *Future-Proof*, *No-Duplication*, *Context Budget*).

## 5. Vấn Đề Mở / Lưu Ý
- Không có blocker hay sai lệch so với Master Plan.
- Sẵn sàng chuyển tiếp sang **Stage 4: Data, Regime, Signal & Live Ops Skills (5) — Đợt 3**.
