# Handoff — Stage 2: Core Research & Audit Skills — Đợt 1 (3 Skills Sống Còn)

> File bàn giao gọn ≤ 150 dòng cho Stage 3.

## 1. Tóm Tắt Đã Hoàn Thành
- Đã xây dựng trọn bộ **3 Core Research & Audit Skills** chuẩn quỹ định lượng (Institutional Quant Standard), 100% **Project-Agnostic / Zero Repo Coupling**, áp dụng **Progressive Disclosure** và phủ đa lớp tài sản (*Crypto 24/7*, *Equities/ETF*, *Futures/FX*):
  1. **`alpha-hypothesis-design`** (`SKILL.md` + `resources/research_spec_template.md`): Quy trình lập Pre-Registered Research Spec trước khi backtest — Self-Discovery & Gap Check, cơ chế kinh tế & *adverse regimes*, hợp đồng dữ liệu & chi phí đa lớp tài sản, tách bạch 3 lớp (Signal / Sizing / Execution), khóa `IS / OOS / True Holdout`, ngân sách `N_trials`, và tiêu chí Pass/Fail + Kill Criteria.
  2. **`backtest-forensic-audit`** (`SKILL.md` + `references/red_flags_checklist.md`): Quy trình kiểm toán pháp y kết quả backtest — Self-Discovery & Gap Check, Truncation/Prefix Invariance Test, bar-to-fill & HTF causality, Gross vs Net & Cost `2x`/Delay `+1 bar`, limit/stop gap-fill & intrabar worst-case SL/TP, Accounting Conservation Identity, MTM Drawdown, annualization check, bảng Red Flags (`CRITICAL`/`MAJOR`/`MINOR`) và verdict `CLEAN` / `SUSPECT — REMEDIATE` / `INVALID — REJECT`.
  3. **`robustness-and-validation`** (`SKILL.md` + `references/validation_thresholds.md`): Giao thức kiểm định thống kê chống overfitting — Self-Discovery & Gap Check, `N_trials` & PSR/DSR (phi chuẩn), Walk-Forward Analysis (WFE), Purged & Embargoed CV / CPCV (PBO), Parameter Plateau (±10%–20%), Cost `1x`/`1.5x`/`2x` & perturbation, Top-5% outlier removal, Block Bootstrap (95% CI & 95th/99th MaxDD), đa chế độ thị trường theo lớp tài sản, cổng mở Holdout 1 lần duy nhất và verdict `PASS — READY FOR PRE-LIVE` / `CONDITIONAL — ITERATE` / `REJECT — ARCHIVE`.

## 2. Danh Sách File Đã Tạo / Sửa
| File | Trạng thái | Số dòng | Kích thước | Kiểm chứng |
| :--- | :---: | :---: | :---: | :--- |
| `.agents/skills/alpha-hypothesis-design/SKILL.md` | `New` | 79 | 8,754 B | Frontmatter OK, 1 rel link OK, Self-Discovery OK, 0 repo refs |
| `.agents/skills/alpha-hypothesis-design/resources/research_spec_template.md` | `New` | 110 | 6,957 B | 0 repo refs |
| `.agents/skills/backtest-forensic-audit/SKILL.md` | `New` | 86 | 8,857 B | Frontmatter OK, 1 rel link OK, Self-Discovery OK, 0 repo refs |
| `.agents/skills/backtest-forensic-audit/references/red_flags_checklist.md` | `New` | 75 | 9,602 B | 0 repo refs |
| `.agents/skills/robustness-and-validation/SKILL.md` | `New` | 85 | 9,243 B | Frontmatter OK, 1 rel link OK, Self-Discovery OK, 0 repo refs |
| `.agents/skills/robustness-and-validation/references/validation_thresholds.md` | `New` | 77 | 8,687 B | 0 repo refs |
| `docs/plans/20261129_quant-rules-and-skills/progress.md` | `Modified` | — | — | Đánh dấu Stage 2 = `DONE` |
| `docs/plans/20261129_quant-rules-and-skills/handoff_stage_02.md` | `New` | — | — | Handoff Stage 2 |

## 3. Contracts & Điểm Nối Cho Stage 3 (Governance Rules & Portfolio/Risk Skills)
- **Chuỗi vòng đời đã nối kín Đợt 1**: `alpha-hypothesis-design` (`SPEC_APPROVED`) → `backtest-forensic-audit` (`CLEAN`) → `robustness-and-validation` (`PASS — READY FOR PRE-LIVE`).
- **Điểm nối bắt buộc sang Stage 3**:
  - `quant-data-time-integrity.md` đồng bộ với hợp đồng dữ liệu UTC/HTF/PIT/corporate actions/funding/roll trong `alpha-hypothesis-design` và `backtest-forensic-audit`.
  - `quant-strategy-separation.md` đồng bộ với nguyên tắc tách bạch 3 lớp (*Signal/Forecast*, *Position Sizing & Risk*, *Portfolio Allocation*) đã đặt làm chuẩn ở `alpha-hypothesis-design`.
  - `quant-live-safety-and-parity.md` đón tiếp đầu ra `PASS — READY FOR PRE-LIVE` từ `robustness-and-validation`.
  - 3 Skills Stage 3 (`position-sizing-and-risk-engine`, `portfolio-construction-and-correlation`, `tearsheet-diagnostic-review`) **MUST** giữ cùng chuẩn: `SKILL.md` ≤ 160 dòng & ≤ 16 KB, Bước 0 `Self-Discovery & Gap Check`, YAML frontmatter song ngữ Việt + Anh, relative links `./references/...`, đa lớp tài sản và **0 từ khóa repo-specific**.

## 4. Kết Quả Kiểm Chứng (Exit Gate)
- `compileall`: `N/A` (không sửa mã Python).
- `unittest`: `N/A` (unit test tổng xác thực toàn bộ 7 Rules & 11 Skills sẽ triển khai ở Stage T).
- **Automated Skill Validation (Python)**: `PASS` 6/6 files — 3/3 `SKILL.md` có YAML frontmatter chuẩn (`name` khớp tên thư mục, `description` song ngữ Việt + Anh), số dòng 79–86 (≤ 160), dung lượng 8,754–9,243 B (≤ 16,384 B), 3/3 relative links tồn tại thực tế, 3/3 có Bước 0 Self-Discovery & Gap Check, và 0/16 từ khóa repo-specific cấm trên cả 6 file.
- **Portability Litmus Test**: 4/4 tiêu chí đạt (*Copy-Paste*, *Future-Proof*, *No-Duplication*, *Context Budget*).

## 5. Vấn Đề Mở / Lưu Ý
- Không có blocker hay sai lệch so với Master Plan.
- Sẵn sàng chuyển tiếp sang **Stage 3: Governance Rules (3) & Portfolio/Risk Skills (3) — Đợt 2**.
