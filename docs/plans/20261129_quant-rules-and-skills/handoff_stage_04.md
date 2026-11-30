# Handoff — Stage 4: Data, Regime, Signal & Live Operations Skills (5) — Đợt 3

> File bàn giao gọn ≤ 150 dòng cho Stage T (Verification, Budget & Portability Testing).

## 1. Tóm Tắt Đã Hoàn Thành
- Đã hoàn thiện **5 Quant Skills** đợt cuối (khép kín đủ **7/7 Quant Rules** và **11/11 Quant Skills** theo Master Plan), 100% **Project-Agnostic / Zero Repo Coupling**, áp dụng **Progressive Disclosure** và phủ đa lớp tài sản (*Crypto 24/7*, *Equities/ETF*, *Futures/FX*):
  1. **`market-data-audit`** (`SKILL.md`): Bước 0 Self-Discovery & Gap Check; kiểm toán UTC monotonicity, `bar_open`/`bar_close` và missing bars theo lịch thị trường từng lớp tài sản; kiểm toán bất biến OHLCV ($H \ge \max(O,C) \ge \min(O,C) \ge L$, $V \ge 0$), phát hiện bad ticks/stale bars và cơ chế *Quarantine* (cấm `bfill`/nội suy); kiểm toán chuyên biệt Crypto (Spot vs Perp, Mark/Index price, Funding Rate), Equities (split/dividend, adjusted vs unadjusted, survivorship bias) và Futures/FX (roll rules, back-adjusted vs unadjusted, FX swap); xác thực HTF resampling, đồng bộ đa lịch và Data Quality Scorecard.
  2. **`market-regime-analysis`** (`SKILL.md`): Bước 0 Self-Discovery & Gap Check; 3 trục chế độ trực giao (Volatility, Trend vs Chop/Mean-Reversion, Cross-Asset Correlation/Liquidity theo lớp tài sản); quy tắc chống look-ahead tuyệt đối khi gán nhãn regime (tách *Ex-Post Diagnostic* vs *Causal Online*, dùng *HMM Filtered Probability* $P(S_t \mid \mathcal{F}_t)$ thay vì smoothed, hysteresis chống whipsaw); chẩn đoán *Conditional Edge* & *Detection Lag*; ưu tiên *Soft Scaling* / ghép chiến lược bù trừ và bắt buộc Ablation + OOS proof.
  3. **`signal-and-forecast-engineering`** (`SKILL.md`): Bước 0 Self-Discovery & Gap Check; chống non-stationarity (log-return, vol-normalized diff, causal Z-score, fractional differentiation) + winsorization nhân quả theo lớp tài sản; chuẩn hóa **Continuous Scaled Forecast** ($\mathbb{E}[|f|] \approx 10$, chặn biên đối xứng $\pm 20$, ước lượng scalar nhân quả); kết hợp đa tín hiệu với **Forecast Diversification Multiplier (FDM)** (shrinkage ma trận tương quan, $\text{FDM}_{\max} \le 2.5$); kiểm định độc lập tầng Signal (Rank IC, ICIR, Signal Decay Curve, Quantile Monotonicity, Turnover Hygiene & Signal Ablation).
  4. **`pre-live-readiness-gate`** (`SKILL.md` + `resources/go_no_go_checklist.md`): Bước 0 Self-Discovery & Hard Blocker Check; cổng bằng chứng nghiên cứu (Alpha Spec, Forensic Audit, Robustness, Portfolio/Risk); **Golden Parity Replay** (sai lệch logic = 0); yêu cầu **Shadow/Paper liên tục** + **Chaos & Recovery Drills** (timeout/429 idempotency, partial fill, crash/restart reconciliation, stale data guard, Fail-Closed Kill-Switch); vận hành theo lớp tài sản; lộ trình tăng vốn **Canary Ramp-Up (5–10% → 25% → 50% → 100%)** và bảng kiểm 6 nhóm A–F có phân loại `HARD BLOCKER` / `REQUIRED`.
  5. **`live-drift-and-postmortem`** (`SKILL.md` + `resources/postmortem_template.md`): Bước 0 Self-Discovery & Observability Gap; phân rã độ lệch 3 lớp (*Paper vs Backtest Replay* = Parity Bug; *Live vs Paper* = Execution Drift / Implementation Shortfall gồm Delay, Spread/Impact, Missed-Fill, Fees/Carry theo bps; *Backtest Replay vs OOS* = Market/Model Drift); chẩn đoán Variance vs Regime Shift vs Alpha Decay (Block Bootstrap, CUSUM/Page-Hinkley, Regime Consistency); thang phản ứng 3 mức (`Watch` / `De-Risk` / `Halt`) + kỷ luật *Strategy Retirement*; quy trình **Blameless Postmortem** (5 Whys, CAPA, Regression Test, cập nhật ngược Cost Model và Re-Entry Gate).

## 2. Danh Sách File Đã Tạo / Sửa
| File | Trạng thái | Số dòng | Kích thước | Kiểm chứng |
| :--- | :---: | :---: | :---: | :--- |
| `.agents/skills/market-data-audit/SKILL.md` | `New` | 63 | 8,645 B | Frontmatter OK, Self-Discovery OK, 0 broken links, 0 repo refs |
| `.agents/skills/market-regime-analysis/SKILL.md` | `New` | 64 | 8,582 B | Frontmatter OK, Self-Discovery OK, 0 broken links, 0 repo refs |
| `.agents/skills/signal-and-forecast-engineering/SKILL.md` | `New` | 65 | 9,322 B | Frontmatter OK, Self-Discovery OK, 0 broken links, 0 repo refs |
| `.agents/skills/pre-live-readiness-gate/SKILL.md` | `New` | 57 | 7,895 B | Frontmatter OK, Self-Discovery OK, 2 rel links OK, 0 repo refs |
| `.agents/skills/pre-live-readiness-gate/resources/go_no_go_checklist.md` | `New` | 73 | 6,655 B | 0 repo refs |
| `.agents/skills/live-drift-and-postmortem/SKILL.md` | `New` | 62 | 9,473 B | Frontmatter OK, Self-Discovery OK, 2 rel links OK, 0 repo refs |
| `.agents/skills/live-drift-and-postmortem/resources/postmortem_template.md` | `New` | 64 | 5,034 B | 0 repo refs |
| `docs/plans/20261129_quant-rules-and-skills/progress.md` | `Modified` | — | — | Đánh dấu Stage 4 = `DONE` |
| `docs/plans/20261129_quant-rules-and-skills/handoff_stage_04.md` | `New` | — | — | Handoff Stage 4 |

## 3. Contracts & Điểm Nối Cho Stage T (Verification, Budget & Portability Testing)
- **Tổng phạm vi cần kiểm thử ở Stage T**: Đủ **7 Quant Rules** (`.agents/rules/quant-*.md`) và **11 Quant Skills** (`.agents/skills/<quant-skill>/` gồm 11 `SKILL.md` + 7 file `resources/`/`references/` = **25 files chuẩn Quant**).
- **Danh sách đầy đủ 11 Quant Skills** để viết `tests/test_quant_agent_customizations.py`:
  1. `market-data-audit`
  2. `market-regime-analysis`
  3. `signal-and-forecast-engineering`
  4. `alpha-hypothesis-design` (`+ resources/research_spec_template.md`)
  5. `backtest-forensic-audit` (`+ references/red_flags_checklist.md`)
  6. `robustness-and-validation` (`+ references/validation_thresholds.md`)
  7. `position-sizing-and-risk-engine` (`+ references/sizing_models.md`)
  8. `portfolio-construction-and-correlation`
  9. `tearsheet-diagnostic-review` (`+ references/metric_benchmarks.md`)
  10. `pre-live-readiness-gate` (`+ resources/go_no_go_checklist.md`)
  11. `live-drift-and-postmortem` (`+ resources/postmortem_template.md`)
- **Acceptance Criteria cần khóa bằng Unit Test ở Stage T**: Frontmatter YAML chuẩn (`trigger: model_decision` cho 7 Rules; `name == folder` cho 11 Skills), ngưỡng dòng & byte (Rule ≤ 100L / ≤ 8KB; Skill ≤ 160L / ≤ 16KB), 100% relative links tồn tại, Bước 0 `Self-Discovery` có mặt ở 11/11 Skills, **Portability Assertion (0 từ khóa repo-specific cấm)** trên cả 25 files, ước tính tổng context budget an toàn dưới 20,000 tokens, và full `unittest discover` + `compileall` PASS.

## 4. Kết Quả Kiểm Chứng (Exit Gate)
- `compileall`: `N/A` (không sửa mã Python).
- `unittest`: `N/A` (bộ test xác thực tổng thể sẽ được triển khai ở Stage T).
- **Automated Validation (Python)**: `PASS` 7/7 files — 5/5 `SKILL.md` có YAML frontmatter hợp lệ (`name` khớp tên thư mục, `description` song ngữ Việt + Anh), số dòng 57–65 (≤ 160), dung lượng 7,895–9,473 B (≤ 16,384 B), 5/5 có `Self-Discovery`, 4/4 relative links `./resources/...` tồn tại thực tế; 0/17 từ khóa repo-specific cấm trên toàn bộ 7 file.
- **Portability Litmus Test**: 4/4 tiêu chí đạt (*Copy-Paste*, *Future-Proof*, *No-Duplication*, *Context Budget*).

## 5. Vấn Đề Mở / Lưu Ý
- Không có blocker hay sai lệch so với Master Plan.
- Sẵn sàng chuyển tiếp sang **Stage T: Verification, Budget & Portability Testing**.
