# Handoff — Stage 1: Core Quant Rules — Đợt 1 (4 Rules Chống Sai Lệch Cốt Lõi)

> File bàn giao gọn ≤ 150 dòng cho Stage 2.

## 1. Tóm Tắt Đã Hoàn Thành
- Đã xây dựng trọn bộ **4 Core Quant Rules** chuẩn quỹ định lượng (Institutional Quant Standard), 100% **Project-Agnostic / Zero Repo Coupling**, phủ đa lớp tài sản (*Crypto 24/7*, *Equities/ETF*, *Futures/FX*):
  1. **No Look-Ahead & Causality**: nhân quả tín hiệu–khớp lệnh (`t` → `t+1`), causal HTF alignment, chống ML/scaler leakage, Purged & Embargoed split, Point-in-Time & chống survivorship/selection bias.
  2. **Execution & Cost Realism**: all-in costs (maker/taker commission, spread, slippage), cost stress `2x`, limit/stop gap-fill & worst-case intrabar SL/TP, liquidity participation cap & market impact, holding costs (funding, borrow, roll/carry).
  3. **Statistical Rigor**: hypothesis-first, holdout hygiene, `N_trials` & multiple-testing correction (DSR/PSR/FDR/SPA), WFA/CPCV/PBO, parameter plateau (±10–20%), cỡ mẫu, outlier dependency, block-bootstrap & đa chế độ thị trường.
  4. **Numerical & Financial Integrity**: annualization chuẩn theo lớp tài sản (252 / 365 / 252–260) & tần suất, simple vs log returns, CAGR, mark-to-market drawdown, đồng nhất thức bảo toàn sổ cái, edge cases (`NaN`/`Inf`/chia 0/bankruptcy), `tick_size`/`step_size` (`floor`) & float drift.

## 2. Danh Sách File Đã Tạo / Sửa
| File | Trạng thái | Số dòng | Kích thước | Frontmatter & Portability |
| :--- | :---: | :---: | :---: | :--- |
| `.agents/rules/quant-no-lookahead-and-leakage.md` | `New` | 33 | 4,355 B | `trigger: model_decision`, 0 repo refs |
| `.agents/rules/quant-realistic-execution-and-costs.md` | `New` | 36 | 4,387 B | `trigger: model_decision`, 0 repo refs |
| `.agents/rules/quant-statistical-rigor.md` | `New` | 39 | 4,308 B | `trigger: model_decision`, 0 repo refs |
| `.agents/rules/quant-numerical-and-financial-integrity.md` | `New` | 40 | 4,647 B | `trigger: model_decision`, 0 repo refs |
| `docs/plans/20261129_quant-rules-and-skills/progress.md` | `Modified` | — | — | Đánh dấu Stage 1 = `DONE` |
| `docs/plans/20261129_quant-rules-and-skills/handoff_stage_01.md` | `New` | — | — | Handoff Stage 1 |

## 3. Contracts & Điểm Nối Cho Stage 2 (Core Research & Audit Skills)
- **Bộ 3 Skills Stage 2** (`alpha-hypothesis-design`, `backtest-forensic-audit`, `robustness-and-validation`) **MUST** đồng bộ thuật ngữ và không mâu thuẫn với 4 Rules đã tạo:
  - `alpha-hypothesis-design` nối trực tiếp với **Statistical Rigor** (economic rationale, `N_trials`, tiêu chí Pass/Fail định trước, holdout hygiene, phạm vi lớp tài sản).
  - `backtest-forensic-audit` nối trực tiếp với **No Look-Ahead**, **Execution & Cost Realism** và **Numerical Integrity** (Truncation/Prefix Invariance Test, Gross vs Net, Cost 2x, gap-fill/worst-case intrabar, accounting conservation identity, mark-to-market drawdown).
  - `robustness-and-validation` nối trực tiếp với **Statistical Rigor** (WFA, CPCV/PBO, DSR/PSR, parameter plateau ±10–20%, block-bootstrap, top-5% outlier removal, đa chế độ thị trường theo lớp tài sản).
- **Quy chuẩn bắt buộc cho Stage 2**:
  - `SKILL.md` ≤ 160 dòng; YAML frontmatter có `name` khớp tên thư mục và `description` song ngữ Việt + Anh (rõ *what* & *when*).
  - Áp dụng **Progressive Disclosure**: đẩy template vào `resources/` và bảng ngưỡng/red flags vào `references/`, dùng relative links (`./resources/...`, `./references/...`).
  - Bước đầu tiên của mỗi Skill **MUST** là **Self-Discovery & Gap Check** (tự khảo sát codebase hiện hành, ánh xạ thành phần tương ứng, chỉ ra khoảng trống so với chuẩn ngành).
  - **Zero Repo Coupling**: 0 từ khóa repo-specific trong cả `SKILL.md`, `resources/` và `references/`.

## 4. Kết Quả Kiểm Chứng (Exit Gate)
- `compileall`: `N/A` (không sửa mã Python).
- `unittest`: `N/A` (unit test xác thực toàn bộ Rules & Skills thực hiện ở Stage T).
- **Automated Rule Validation (Python)**: `PASS` 4/4 file — YAML frontmatter hợp lệ (`trigger: model_decision`, `description` song ngữ), số dòng 33–40 (≤ 100), dung lượng 4,308–4,647 B (≤ 6,144 B), tổng 17,697 B, đủ 3 mục cấu trúc chuẩn, 0/14 từ khóa repo-specific cấm.
- **Portability Litmus Test**: 4/4 tiêu chí đạt (*Copy-Paste*, *Future-Proof*, *No-Duplication*, *Context Budget*).

## 5. Vấn Đề Mở / Lưu Ý
- Không có blocker hay sai lệch so với Master Plan.
- Sẵn sàng chuyển tiếp sang **Stage 2: Core Research & Audit Skills — Đợt 1 (3 Skills Sống Còn)**.
