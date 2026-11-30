# Cẩm Nang Bộ Quant Trading Rules & Skills (Chuẩn Ngành & Khả Chuyển 100%)

Tài liệu này hướng dẫn tra cứu, kích hoạt thực chiến, bảo trì và di chuyển (**migrate / đóng gói**) trọn bộ **7 Quant Rules** (`.agents/rules/quant-*.md`) và **11 Quant Skills** (`.agents/skills/<skill>/`) được thiết kế theo chuẩn mực thực chiến của các quỹ định lượng (*CTA / Trend-Following / Systematic Trading / Stat-Arb*).

> **Đặc tính cốt lõi**: Toàn bộ 25 file (7 Rules + 11 `SKILL.md` + 7 `resources/`/`references/`) đạt chuẩn **Zero Repo Coupling** — hoàn toàn độc lập với cấu trúc code, tên class hay cờ CLI của bất kỳ dự án cụ thể nào. Bạn có thể mang nguyên khối sang hệ thống Quant mới (NautilusTrader, QuantConnect/LEAN, Backtrader, hoặc hệ thống tự xây v2) mà không cần viết lại.

---

## 1. Bản Đồ Tổng Quan Theo 4 Giai Đoạn Vòng Đời Quant

Bộ Rules đóng vai trò **hàng rào phòng vệ tự động** (áp dụng xuyên suốt), trong khi bộ Skills đóng vai trò **quy trình tác nghiệp chuẩn** theo 4 giai đoạn vòng đời nghiên cứu – vận hành:

```mermaid
flowchart LR
    subgraph G1["1. Data, Regime & Signal"]
        S1["market-data-audit"] --> S2["market-regime-analysis"] --> S3["signal-and-forecast-engineering"]
    end
    subgraph G2["2. Research, Forensic & Validation"]
        S4["alpha-hypothesis-design"] --> S5["backtest-forensic-audit"] --> S6["robustness-and-validation"]
    end
    subgraph G3["3. Risk, Portfolio & Tearsheet"]
        S7["position-sizing-and-risk-engine"] --> S8["portfolio-construction-and-correlation"] --> S9["tearsheet-diagnostic-review"]
    end
    subgraph G4["4. Pre-Live Gate & Live Ops"]
        S10["pre-live-readiness-gate"] --> S11["live-drift-and-postmortem"]
    end
    G1 --> G2 --> G3 --> G4
    S11 -. "Alpha decay / Sự cố" .-> S4
```

### 1.1. Bảng Tra Cứu Nhanh 7 Quant Rules (Hàng Rào Phòng Vệ Tự Động)

Tất cả 7 Quant Rules đều dùng `trigger: model_decision` (tự động nạp khi ngữ cảnh cuộc hội thoại chạm đúng phạm vi chuyên môn, bảo vệ ngân sách context).

| # | Rule File | Trọng tâm bảo vệ | Kích hoạt khi làm việc với |
| :-: | :--- | :--- | :--- |
| 1 | [quant-no-lookahead-and-leakage.md](../.agents/rules/quant-no-lookahead-and-leakage.md) | Chống Look-Ahead Bias, Data Leakage, vi phạm Point-in-Time & Survivorship Bias | Feature, chỉ báo, MTF alignment, ML chuỗi thời gian, lọc vũ trụ, simulator |
| 2 | [quant-realistic-execution-and-costs.md](../.agents/rules/quant-realistic-execution-and-costs.md) | Mô phỏng khớp lệnh thực tế, phí, spread, slippage, market impact, funding/borrow/roll | Backtest execution, mô hình chi phí, so sánh hiệu suất Gross vs Net |
| 3 | [quant-statistical-rigor.md](../.agents/rules/quant-statistical-rigor.md) | Kỷ luật thống kê, chống Overfitting, Data Snooping, kiểm soát `N_trials`, WFA/CPCV/DSR/PBO | Thiết kế giả thuyết, tối ưu tham số, kiểm định OOS và niêm phong Holdout |
| 4 | [quant-numerical-and-financial-integrity.md](../.agents/rules/quant-numerical-and-financial-integrity.md) | Chuẩn hóa năm đúng lớp tài sản, MTM drawdown, bảo toàn sổ cái, NaN/Inf, phá sản, tick/lot | Performance metrics, kế toán equity/PnL, ký quỹ, làm tròn khối lượng/giá |
| 5 | [quant-data-time-integrity.md](../.agents/rules/quant-data-time-integrity.md) | Chuẩn hóa thời gian UTC, bất biến OHLCV, resampling HTF nhân quả, corporate actions/roll | Tải, làm sạch, resample, đồng bộ đa tài sản và kiểm toán dữ liệu thị trường |
| 6 | [quant-strategy-separation.md](../.agents/rules/quant-strategy-separation.md) | Tách bạch kiến trúc 4 lớp (`Signal/Forecast`, `Sizing & Risk`, `Portfolio`, `Execution`) | Thiết kế/refactor chiến lược, bộ lọc rủi ro, phân bổ danh mục, ablation test |
| 7 | [quant-live-safety-and-parity.md](../.agents/rules/quant-live-safety-and-parity.md) | An toàn giao dịch thực, `dry_run` mặc định, idempotent order, reconciliation, kill-switch | Paper trading, live execution gateway, pre-trade risk, Research–Live Parity |

### 1.2. Bảng Tra Cứu Nhanh 11 Quant Skills (Theo 4 Giai Đoạn Vòng Đời)

| Giai đoạn | Skill (`SKILL.md`) | Mục đích & Đầu ra chính | Tài liệu đính kèm (`resources/` / `references/`) |
| :--- | :--- | :--- | :--- |
| **1. Data, Regime & Signal** | [market-data-audit](../.agents/skills/market-data-audit/SKILL.md) | Kiểm toán UTC, missing bars, OHLCV invariants, outlier quarantine, corporate actions/roll/funding, HTF alignment (`CLEAN` / `WARNING` / `BLOCKED`) | *(Độc lập)* |
| **1. Data, Regime & Signal** | [market-regime-analysis](../.agents/skills/market-regime-analysis/SKILL.md) | Phân loại chế độ thị trường nhân quả (Vol, Trend/Chop, Correlation), HMM filtered prob, hysteresis, phân rã edge theo regime | *(Độc lập)* |
| **1. Data, Regime & Signal** | [signal-and-forecast-engineering](../.agents/skills/signal-and-forecast-engineering/SKILL.md) | Chuẩn hóa tín hiệu dừng thành Scaled Forecast ($\mathbb{E}[\|f\|]=10$, cap $\pm 20$), tổ hợp FDM, kiểm định Rank IC/ICIR, Signal Decay, Turnover | *(Độc lập)* |
| **2. Research, Forensic & Validation** | [alpha-hypothesis-design](../.agents/skills/alpha-hypothesis-design/SKILL.md) | Lập *Pre-Registered Research Spec* trước khi backtest: cơ sở kinh tế, failure modes, tách 4 lớp, khóa `IS/OOS/Holdout`, `N_trials`, Kill Criteria | [research_spec_template.md](../.agents/skills/alpha-hypothesis-design/resources/research_spec_template.md) |
| **2. Research, Forensic & Validation** | [backtest-forensic-audit](../.agents/skills/backtest-forensic-audit/SKILL.md) | Kiểm toán pháp y: Truncation Test, `+1 bar` delay, Gross vs Net, Cost `2x`, intrabar SL/TP collision, accounting conservation (`CLEAN` / `SUSPICIOUS` / `INVALID`) | [red_flags_checklist.md](../.agents/skills/backtest-forensic-audit/references/red_flags_checklist.md) |
| **2. Research, Forensic & Validation** | [robustness-and-validation](../.agents/skills/robustness-and-validation/SKILL.md) | Kiểm định chống overfitting: WFA, Purged/Embargoed K-Fold, CPCV, PBO, PSR/DSR, Parameter Plateau, Block Bootstrap, Outlier Removal, True Holdout | [validation_thresholds.md](../.agents/skills/robustness-and-validation/references/validation_thresholds.md) |
| **3. Risk, Portfolio & Tearsheet** | [position-sizing-and-risk-engine](../.agents/skills/position-sizing-and-risk-engine/SKILL.md) | Thiết kế/kiểm toán Volatility Targeting (EWMA/ATR), Fractional Kelly, `vol_floor`, Position Inertia, Drawdown De-risking, Circuit Breaker | [sizing_models.md](../.agents/skills/position-sizing-and-risk-engine/references/sizing_models.md) |
| **3. Risk, Portfolio & Tearsheet** | [portfolio-construction-and-correlation](../.agents/skills/portfolio-construction-and-correlation/SKILL.md) | Ước lượng hiệp phương sai nhân quả có shrinkage, Inverse-Vol/ERC/HRP, IDM có trần, kiểm toán ENB & Tail Correlation Breakdown stress test | *(Độc lập)* |
| **3. Risk, Portfolio & Tearsheet** | [tearsheet-diagnostic-review](../.agents/skills/tearsheet-diagnostic-review/SKILL.md) | Chẩn đoán 5 trụ cột hiệu suất, tách Alpha vs Beta, nhận diện 8 bệnh lý đường cong vốn và quy kết đúng lớp kiến trúc gốc rễ | [metric_benchmarks.md](../.agents/skills/tearsheet-diagnostic-review/references/metric_benchmarks.md) |
| **4. Pre-Live & Live Ops** | [pre-live-readiness-gate](../.agents/skills/pre-live-readiness-gate/SKILL.md) | Cổng Go/No-Go trước Paper/Live: Research–Live Parity, Shadow Paper, Chaos Failure Drills, Pre-Trade Risk, Fail-Closed Kill-Switch, Canary Ramp-up | [go_no_go_checklist.md](../.agents/skills/pre-live-readiness-gate/resources/go_no_go_checklist.md) |
| **4. Pre-Live & Live Ops** | [live-drift-and-postmortem](../.agents/skills/live-drift-and-postmortem/SKILL.md) | Phân rã độ lệch Live vs Paper vs Backtest, Implementation Shortfall, CUSUM drawdown, phân biệt Alpha Decay vs Regime Shift, Blameless Postmortem | [postmortem_template.md](../.agents/skills/live-drift-and-postmortem/resources/postmortem_template.md) |

---

## 2. Cách Kích Hoạt Thực Chiến Trong Antigravity

- **Kích hoạt tự nhiên (khuyến nghị)**: Chỉ cần mô tả đúng nhu cầu nghiên cứu hoặc vận hành bằng tiếng Việt hoặc tiếng Anh; YAML `description` song ngữ sẽ giúp Antigravity tự động chọn đúng Skill và nạp kèm các Quant Rules liên quan.
- **Gọi đích danh (khi cần khóa quy trình chặt)**: Nhắc trực tiếp tên Skill (ví dụ: *"Dùng skill `backtest-forensic-audit` để kiểm toán kết quả backtest này"*).

### Ví Dụ Prompt Thực Chiến Theo Tình Huống

| Tình huống công việc | Ví dụ Prompt | Rules & Skill sẽ tự động kích hoạt |
| :--- | :--- | :--- |
| **Nạp dữ liệu mới hoặc nghi lỗi nến** | *"Kiểm toán bộ dữ liệu OHLCV BTCUSD 1h và 1d mới tải về: kiểm tra lệch múi giờ UTC, nến khuyết, spike và đồng bộ HTF."* | `market-data-audit` + `quant-data-time-integrity` |
| **Bắt đầu nghiên cứu ý tưởng chiến lược mới** | *"Tôi muốn nghiên cứu chiến lược breakout đa khung cho Crypto Perp. Hãy lập Pre-Registered Research Spec, khóa tập IS/OOS/Holdout và ngân sách N_trials trước khi code."* | `alpha-hypothesis-design` + `quant-statistical-rigor`, `quant-strategy-separation` |
| **Chuẩn hóa tín hiệu thô sang Forecast** | *"Chuyển 3 rule EWMAC và Breakout thành Scaled Forecast E[\|f\|]=10, tính FDM nhân quả và kiểm tra Rank IC / Signal Decay."* | `signal-and-forecast-engineering` + `quant-no-lookahead-and-leakage`, `quant-strategy-separation` |
| **Kết quả backtest đầu tiên đẹp bất thường** | *"Backtest vừa ra Sharpe 2.8 trên khung 1d. Hãy kiểm toán pháp y toàn diện: truncation test, delay +1 bar, chi phí 2x và sổ cái."* | `backtest-forensic-audit` + `quant-no-lookahead-and-leakage`, `quant-realistic-execution-and-costs`, `quant-numerical-and-financial-integrity` |
| **Kiểm định chống overfitting trước khi tin tưởng** | *"Chiến lược đã pass forensic audit. Hãy thiết kế và chấm điểm kiểm định WFA, CPCV/PBO, Deflated Sharpe, Parameter Plateau và Block Bootstrap."* | `robustness-and-validation` + `quant-statistical-rigor` |
| **Phân tích chế độ thị trường & bệnh lý tearsheet** | *"Chẩn đoán tearsheet OOS này: tách Alpha vs Beta, phân rã theo regime High/Low-Vol và chỉ rõ nguyên nhân drawdown kéo dài."* | `tearsheet-diagnostic-review`, `market-regime-analysis` + `quant-numerical-and-financial-integrity` |
| **Thiết kế Risk Engine & ghép danh mục đa mã** | *"Thiết kế Volatility Targeting kèm Position Inertia và tính trọng số phân bổ HRP/Inverse-Vol có IDM cap cho danh mục 8 tài sản, kèm stress test tương quan."* | `position-sizing-and-risk-engine`, `portfolio-construction-and-correlation` + `quant-strategy-separation` |
| **Duyệt Go/No-Go lên Paper/Live & hậu kiểm drift** | *"Chạy cổng Pre-Live Readiness Gate trước khi bật live vốn nhỏ (canary 10%), kiểm tra parity và kịch bản kill-switch fail-closed."* | `pre-live-readiness-gate` + `quant-live-safety-and-parity` |
| **Live lệch kỳ vọng hoặc xảy ra sự cố khớp lệnh** | *"Tuần qua slippage live tăng gấp đôi mô phỏng và PnL lệch paper 1.4%. Hãy phân rã execution drift và lập blameless postmortem theo 5 Whys."* | `live-drift-and-postmortem` + `quant-live-safety-and-parity`, `quant-realistic-execution-and-costs` |

---

## 3. Kiến Trúc Thiết Kế: Context Budget, Đa Lớp Tài Sản & Self-Discovery

### 3.1. Bảo Vệ Ngân Sách Context (20,000-Token Budget & Progressive Disclosure)

Hệ thống được thiết kế để không bao giờ gây phình ngữ cảnh:
- **100% Quant Rules dùng `trigger: model_decision`** (không dùng `always_on`); mỗi rule chỉ `33–41 dòng` (`4.3–5.1 KB`), dưới xa trần `100 dòng / 6 KB` (và trần nền tảng `24 KB/rule`).
- **Progressive Disclosure cho Skills**: Khi khởi tạo phiên, Antigravity chỉ nạp metadata `name + description` của Skills; phần thân `SKILL.md` (`57–86 dòng`, `7.9–9.8 KB`, giới hạn `≤ 160 dòng / 16 KB`) và các file `resources/`/`references/` chỉ được đọc theo yêu cầu khi đúng Skill được kích hoạt.

**Số liệu đo thực tế từ Portability & Budget Gate (`tests/test_quant_agent_customizations.py`):**

| Thành phần đo | Số file | Dung lượng | Ước lượng chuẩn (`chars/4`) | Ước lượng bảo thủ UTF-8 (`bytes/3`) | Ngưỡng nền tảng |
| :--- | :---: | :---: | :---: | :---: | :---: |
| 7 Quant Rules (`quant-*.md`) | 7 | `31.18 KB` | `6,634` tokens | `10,642` tokens | — |
| Toàn bộ Rules (`.agents/rules/*.md`) | 10 | `39.26 KB` | `8,382` tokens | `13,400` tokens | — |
| Metadata toàn bộ Skills (`name + description`) | 13 | `7.60 KB` | `1,690` tokens | `2,593` tokens | — |
| **Worst-Case: Toàn bộ 10 Rules + 13 Skill Metadata** | **23** | **`46.85 KB`** | **`10,072` tokens** | **`15,993` tokens** | **`< 20,000` tokens (`PASS`)** |
| Thân 11 Quant `SKILL.md` + 7 file hỗ trợ (on-demand) | 18 | `145.9 KB` | *(Chỉ nạp từng skill khi dùng)* | — | `≤ 16 KB` / `SKILL.md` |

### 3.2. Độ Phủ Đa Lớp Tài Sản (Asset-Class Aware)

Mọi công thức, ngưỡng kiểm định và rủi ro chi phí trong bộ Rules & Skills đều phân tách tường minh theo 3 lớp tài sản chính:

| Tham số chuẩn | Crypto 24/7 | Equities / ETF | Futures / FX |
| :--- | :--- | :--- | :--- |
| **Annualization chuẩn** | `365` ngày/năm (24/7) | `252` phiên/năm | `252 – 260` ngày/năm |
| **Đặc thù dữ liệu** | Không đóng cửa cuối tuần, nhiều sàn, mark price vs last price | Split/dividend total-return vs raw price, Point-in-Time constituents (delisted) | Back-adjusted continuous series cho tín hiệu vs giá hợp đồng thực cho PnL |
| **Chi phí nắm giữ & ẩn** | Maker/Taker, perp **funding rate** (8h), rủi ro depeg/thanh khoản altcoin | **Short borrow fee**, thuế cổ tức, overnight earnings gap | **Rollover cost**, ký quỹ (margin), FX swap/carry (17:00 NY) |

### 3.3. Cơ Chế Self-Discovery & Gap Check

Cả **11/11 Quant Skills** đều bắt buộc bắt đầu bằng **Bước 0: Self-Discovery & Gap Check**:
1. Agent tự khảo sát codebase của dự án đang mở để nhận diện các vai trò trừu tượng (*Market Data Store*, *Signal/Forecast Layer*, *Position Sizing & Risk Engine*, *Portfolio Allocator*, *Execution Simulator*, *Live/Paper Gateway*).
2. Lập bảng **Gap Analysis** chỉ rõ điểm nào codebase hiện tại chưa đạt chuẩn quỹ (ví dụ: chưa mô phỏng funding rate, chưa có khóa Holdout, hoặc còn trộn sizing vào tầng signal).
3. **Không bao giờ hạ chuẩn ngành** để chiều theo thiết kế cũ — mọi khoảng trống hạ tầng được ghi công khai để khắc phục hoặc trừ biên an toàn.

---

## 4. Hướng Dẫn Migrate & Đóng Gói (Portability Guide)

### 4.1. Di Chuyển Nguyên Khối Sang Dự Án Quant Mới (Copy & Verify)

Khi chuyển sang một codebase mới (NautilusTrader, QuantConnect/LEAN, Backtrader, hay hệ thống Quant v2 viết lại từ đầu), thực hiện đúng 3 bước:

1. **Copy trọn bộ chuẩn ngành + meta-rule + test cổng Portability**:
   ```powershell
   # Ví dụ PowerShell: copy từ dự án cũ sang <NEW_QUANT_REPO>
   $Target = "D:\Code\my_new_quant_project"

   # 1) Copy 7 Quant Rules + Meta-Rule chuẩn hóa
   New-Item -ItemType Directory -Force -Path "$Target\.agents\rules" | Out-Null
   Copy-Item ".agents\rules\quant-*.md" "$Target\.agents\rules\"
   Copy-Item ".agents\rules\rule-and-skill-authoring-standards.md" "$Target\.agents\rules\"

   # 2) Copy 11 Quant Skills (giữ nguyên cấu trúc resources/ & references/)
   $Skills = @(
     "market-data-audit", "market-regime-analysis", "signal-and-forecast-engineering",
     "alpha-hypothesis-design", "backtest-forensic-audit", "robustness-and-validation",
     "position-sizing-and-risk-engine", "portfolio-construction-and-correlation",
     "tearsheet-diagnostic-review", "pre-live-readiness-gate", "live-drift-and-postmortem"
   )
   foreach ($s in $Skills) {
     Copy-Item -Recurse -Force ".agents\skills\$s" "$Target\.agents\skills\$s"
   }

   # 3) Copy Portability & Budget Gate test
   New-Item -ItemType Directory -Force -Path "$Target\tests" | Out-Null
   Copy-Item "tests\test_quant_agent_customizations.py" "$Target\tests\"
   ```
2. **Viết `GEMINI.md` riêng cho dự án mới**: Khai báo tech stack, cấu trúc thư mục, lệnh test/CLI và vùng cấm sửa của dự án mới (tách bạch khỏi `.agents/`).
3. **Chạy Portability & Budget Gate tại dự án mới** (yêu cầu Python + `PyYAML`):
   ```powershell
   python -m unittest tests.test_quant_agent_customizations -v
   ```
   *(Mẹo: Bạn có thể bổ sung thêm các định danh nội bộ của dự án mới vào `FORBIDDEN_REPO_PATTERNS` trong `test_quant_agent_customizations.py` để đảm bảo bộ Rules/Skills tiếp tục sạch Zero Repo Coupling qua nhiều thế hệ dự án.)*

### 4.2. Đóng Gói Thành Antigravity Plugin Độc Lập Trong Tương Lai

Khi muốn chia sẻ nội bộ giữa nhiều kho mã nguồn hoặc phát hành phiên bản (SemVer), cấu trúc đóng gói khuyến nghị như sau:

```text
quant-institutional-kit/
├── plugin.json                     # Metadata gói (name, version, description, rules, skills)
├── README.md                       # Tài liệu tổng quan & bản đồ sử dụng
├── rules/
│   ├── rule-and-skill-authoring-standards.md
│   └── quant-*.md                  # 7 Quant Rules (trigger: model_decision)
├── skills/
│   ├── market-data-audit/
│   │   └── SKILL.md
│   ├── alpha-hypothesis-design/
│   │   ├── SKILL.md
│   │   └── resources/research_spec_template.md
│   └── ...                         # Đủ 11 Quant Skills + resources/ + references/
└── tests/
    └── test_quant_agent_customizations.py
```

Ví dụ khung `plugin.json` tối giản:

```json
{
  "name": "quant-institutional-kit",
  "version": "1.0.0",
  "description": "Project-agnostic Quantitative Trading Rules (7) and Skills (11) covering Data, Signal, Alpha Research, Forensic Audit, Validation, Risk, Portfolio, Tearsheet, Pre-Live Gate and Live Drift Ops.",
  "rules": "rules/",
  "skills": "skills/",
  "compatibility": {
    "context_budget_tokens_max": 20000,
    "zero_repo_coupling": true
  }
}
```

---

## 5. Quy Tắc Bảo Trì & Mở Rộng Bộ Rules / Skills

Mọi lần bổ sung, chỉnh sửa hoặc nâng cấp Rule/Skill **bắt buộc** tuân thủ [rule-and-skill-authoring-standards.md](../.agents/rules/rule-and-skill-authoring-standards.md):

1. **Vượt qua 4 bài kiểm tra Portability Litmus Test**:
   - *Copy-Paste Test*: Mang sang dự án khác vẫn đúng 100%, không dính tên package/class/file/CLI của repo hiện tại.
   - *Future-Proof Test*: Vẫn giữ nguyên giá trị nếu toàn bộ codebase bị viết lại từ đầu.
   - *No-Duplication Test*: Không lặp lại nguyên văn nội dung `GEMINI.md` hay các Rule khác.
   - *Context Budget Test*: Rule mới dùng `trigger: model_decision` (`≤ 100 dòng`, `≤ 6 KB`); Skill mới giữ `SKILL.md ≤ 160 dòng` (`≤ 16 KB`), đẩy template vào `resources/` và bảng ngưỡng/công thức vào `references/`, đồng thời có **Bước 0: Self-Discovery & Gap Check**.
2. **Đồng bộ kiểm thử tự động**: Khi thêm Rule, Skill hoặc file hỗ trợ mới, cập nhật các tuple `EXPECTED_QUANT_RULES`, `EXPECTED_QUANT_SKILLS`, `EXPECTED_SUPPORT_FILES` trong [test_quant_agent_customizations.py](../tests/test_quant_agent_customizations.py).
3. **Chạy cổng nghiệm thu trước khi commit**:
   ```powershell
   .\.venv\Scripts\python.exe -m compileall -q main.py quantsystem tests
   .\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v
   ```

---

*Tham chiếu Master Plan triển khai: [docs/plans/20261129_quant-rules-and-skills/00_plan.md](./plans/20261129_quant-rules-and-skills/00_plan.md).*
