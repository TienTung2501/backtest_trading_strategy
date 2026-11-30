---
name: plan-orchestrator
description: >-
  Orchestrate multi-stage plans under docs/plans/<task-slug>/ from a single
  clean master session by delegating each stage (Plan, Code slices, Test,
  Review/Docs) to isolated subagents with strict context budgets, file-backed
  handoffs, and compressed return reports. Use whenever the user asks a master
  agent to coordinate or delegate plan stages to subagents without bloating the
  main conversation context.
---

# Plan Orchestrator (Thin Master + Isolated Stage Subagents)

Quy trình điều phối giúp **Agent Chủ (Orchestrator)** chạy xuyên suốt nhiều Stage của một Master Plan (`docs/plans/<task-slug>/`) trong **1 phiên chat duy nhất** mà vẫn giữ context siêu sạch bằng cách đẩy toàn bộ công việc nặng sang các **Subagent tách biệt ngữ cảnh**.

> **Tương thích hoàn toàn với `staged-task-execution`:** Dùng chung 100% cấu trúc `docs/plans/<YYYYMMDD>_<task-slug>/` (`00_plan.md`, `progress.md`, `handoff_stage_XX.md`). Khác biệt duy nhất là thay vì người dùng tự mở chat mới cho mỗi Stage, Agent Chủ khởi chạy 1 Subagent sạch cho từng Stage.

---

## 1. Luật Cốt Lõi Giữ Context Sạch (Orchestrator Invariants)

Agent Chủ **BẮT BUỘC** tuân thủ 5 nguyên tắc sau:

1. **Thin Orchestrator (Không tự làm việc nặng):**
   - **Cấm** tự đọc hàng loạt file mã nguồn dài, tự sửa code/test hàng loạt, hay tự chạy full test suite và debug traceback trong context chính.
   - Agent Chủ chỉ đọc tối đa 3 loại file điều phối: `progress.md`, `00_plan.md`, và `handoff_stage_XX.md` (≤ 150 dòng).
2. **Isolated Context per Stage (1 Stage = 1 Subagent sạch):**
   - Mỗi Stage trong Plan chạy trên 1 Subagent có conversation riêng để toàn bộ log đọc file, chỉnh sửa, traceback test bị cô lập trong Subagent đó.
   - Không tái sử dụng chung 1 Subagent chạy nối tiếp từ Stage 1 sang Stage 2 hay Stage T (tránh phình context và tránh confirmation bias giữa Coder và Tester).
3. **File-Backed Handoff + Compressed Return Contract:**
   - Subagent ghi đầy đủ contracts, danh sách file sửa và kết quả kiểm chứng vào `handoff_stage_XX.md` (≤ 150 dòng) và cập nhật `progress.md`.
   - Tin nhắn Subagent gửi trả về cho Agent Chủ **bắt buộc ≤ 20 dòng** (chỉ gồm: `STATUS`, `FILES_TOUCHED`, `EXIT_GATE`, `HANDOFF_PATH`, `BLOCKERS`). Tuyệt đối không dán diff code hay log test dài vào tin nhắn trả về.
4. **An Toàn Ghi File (Sequential Write / Parallel Read-Only):**
   - Các Stage có ghi file phụ thuộc nhau (`Stage 1 -> Stage 2 -> Stage T -> Stage D`) chạy **tuần tự** trên `Workspace="inherit"`.
   - Chỉ chạy song song (`parallel` hoặc nhiều `invoke_subagent` cùng lúc) cho các tác vụ **chỉ đọc** (VD: khảo sát codebase, review đa góc nhìn bằng `research`) hoặc khi tách rõ `Workspace="share"`/`"branch"` và có bước hợp nhất rõ ràng.
5. **Giới Hạn Retry & Escalation:**
   - Khi một Stage fail Exit Gate, Agent Chủ điều phối sửa lỗi tối đa **2 vòng retry**. Nếu vẫn thất bại, hoặc chạm vùng cấm (`GEMINI.md` mục 5), hoặc cần đổi kiến trúc/hợp đồng dữ liệu lớn → **DỪNG và hỏi người dùng**.

---

## 2. Phân Vai Subagent (Least Privilege)

Định nghĩa bằng `define_subagent` (hoặc dùng builtin `research` / `self`) theo đúng quyền tối thiểu:

| Vai trò | Subagent | Quyền ghi (`EnableWriteTools`) | Nhiệm vụ chính |
| :--- | :--- | :---: | :--- |
| **Discovery / Reviewer** | `research` *(builtin)* | `False` | Khảo sát codebase cho Stage 0; review độc lập Clean Architecture / look-ahead / edge cases ở Stage D. |
| **Stage Coder** | `stage-coder` *(define)* | `True` | Triển khai đúng 1 lát cắt Stage Code (`Files in Scope`), chạy `compileall` + test cũ chống regression, ghi `handoff_stage_0K.md`. |
| **Stage Tester** | `stage-tester` *(define)* | `True` | Độc lập với Coder; viết unit test nghiệm thu, chạy full `unittest discover` + chạy thử thực nghiệm CLI, ghi `handoff_stage_test.md`. |
| **Stage Docs** | `stage-docs` *(define)* | `True` | Áp dụng sửa nhỏ từ review (nếu có), cập nhật tài liệu kỹ thuật/Spec, ghi `handoff_stage_docs.md`, đóng `progress.md`. |

> Luôn đặt `EnableSubagentTools=False` cho các worker subagent để tránh đệ quy sinh agent mất kiểm soát.

---

## 3. Quy Trình Điều Phối Chuẩn

### Bước 0 — Xác Nhận Plan & Chế Độ Kiểm Soát
1. Đọc `docs/plans/<task-slug>/progress.md` và `00_plan.md`.
2. Nếu chưa có Plan (Stage 0):
   - Giao `research` khảo sát codebase và trả tóm tắt ngắn.
   - Agent Chủ tổng hợp `00_plan.md`, `progress.md`, `handoff_stage_00.md`.
   - **Luôn dừng trình người dùng duyệt Plan** trước khi chạy Stage 1 (trừ khi người dùng đã yêu cầu chạy tự động ngay từ đầu).
3. Xác định chế độ chạy:
   - **Checkpoint Mode *(Mặc định)*:** Báo cáo ngắn cho người dùng sau khi xong Plan (và tại các cổng quan trọng nếu người dùng yêu cầu).
   - **Full-Auto Mode:** Khi người dùng yêu cầu chạy xuyên suốt các Stage đã duyệt (`Stage 1 -> ... -> Stage D`), Agent Chủ tự động chuyển Stage sau mỗi Exit Gate `PASS`.

### Bước 1..N — Điều Phối Các Stage Code (Tuần Tự)
Với từng Stage Code `K` đang ở trạng thái `PENDING`:
1. Kiểm tra `handoff_stage_<K-1>.md` đã tồn tại.
2. Gọi `invoke_subagent` (loại `stage-coder`, `Workspace="inherit"`) bằng **Prompt Mẫu** ở Mục 4.
3. Chờ thông báo hoàn tất (không poll thủ công).
4. Kiểm tra báo cáo nén trả về:
   - Nếu `STATUS: PASS` và Exit Gate đạt → cập nhật tóm tắt tiến độ ngắn cho người dùng (hoặc chuyển thẳng sang Stage kế tiếp).
   - Nếu `STATUS: FAIL` → gửi lại lỗi cốt lõi cho `stage-coder` (qua `send_message` nếu subagent còn gọn, hoặc gọi subagent fix mới nếu đã nhiều vòng) tối đa 2 lần; quá 2 lần thì dừng báo người dùng.

### Bước T — Điều Phối Verification & Testing
1. Gọi `stage-tester` **mới hoàn toàn** (không tái sử dụng `stage-coder`).
2. `stage-tester` viết bộ test nghiệm thu theo `00_plan.md`, chạy `unittest discover` toàn dự án và chạy thử thực nghiệm (không sửa `run.yaml` hay `storage/candles/`), ghi `handoff_stage_test.md`.
3. Nếu phát hiện bug logic trong source code:
   - Agent Chủ **không tự sửa** và không để `stage-tester` sửa lan sang kiến trúc.
   - Giao 1 `stage-coder` fix đúng bug dựa trên báo cáo lỗi từ `handoff_stage_test.md`, sau đó gọi `stage-tester` chạy lại kiểm chứng (tối đa 2 vòng).

### Bước D — Review Độc Lập & Hoàn Thiện Tài Liệu
1. Gọi `research` (chỉ đọc) review toàn bộ file đã tạo/sửa theo checklist: Clean Architecture, zero look-ahead bias, edge cases (`NaN`, chia cho 0, UTC), vùng cấm `GEMINI.md`, tương thích ngược.
2. Gọi `stage-docs` hoàn tất tài liệu, ghi `handoff_stage_docs.md` và cập nhật `progress.md` sang `DONE`.
3. Agent Chủ trình bày **Báo Cáo Tổng Kết Gọn** cho người dùng (kèm link clickable tới các file thay đổi, kết quả test/thực nghiệm và `handoff_stage_docs.md`).

---

## 4. Template Prompt Giao Việc Cho Subagent (Bắt Buộc Áp Dụng)

Mỗi lần gọi `invoke_subagent`, Agent Chủ sử dụng cấu trúc prompt chặt sau:

```text
Bạn là Worker thực thi duy nhất **Stage <K>: <Tên Stage>** cho task `docs/plans/<task-slug>/`.

1. NGỮ CẢNH ĐẦU VÀO (chỉ đọc đúng danh sách sau trước khi làm):
   - `docs/plans/<task-slug>/progress.md`
   - Mục Stage <K> trong `docs/plans/<task-slug>/00_plan.md`
   - `docs/plans/<task-slug>/handoff_stage_<K-1>.md`
   - Chỉ đọc các file nằm trong `Files in Scope` của Stage <K>.

2. PHẠM VI & RÀNG BUỘC:
   - Chỉ thực hiện đúng phạm vi Stage <K>, không nhảy sang Stage sau.
   - Tuân thủ tuyệt đối Clean Architecture và vùng cấm trong `GEMINI.md`.
   - Đánh dấu Stage <K> là `IN_PROGRESS` khi bắt đầu và `DONE` khi đạt Exit Gate trong `progress.md`.

3. EXIT GATE BẮT BUỘC:
   - Chạy `.\.venv\Scripts\python.exe -m compileall -q main.py quantsystem tests` (nếu có sửa code/test).
   - Chạy `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v` (hoặc kiểm chứng bổ sung theo Stage).
   - Ghi file `docs/plans/<task-slug>/handoff_stage_<K>.md` (gọn ≤ 150 dòng theo template chuẩn).

4. ĐỊNH DẠNG BÁO CÁO TRẢ VỀ (BẮT BUỘC ≤ 20 DÒNG — KHÔNG DÁN CODE HOẶC LOG DÀI):
   - STATUS: PASS | FAIL
   - STAGE: Stage <K>
   - FILES_TOUCHED: <danh sách file + New/Modified>
   - EXIT_GATE: compileall=<PASS/FAIL/NA>, unittest=<x/y PASS/FAIL>, extra=<tóm tắt 1 dòng>
   - HANDOFF_PATH: docs/plans/<task-slug>/handoff_stage_<K>.md
   - BLOCKERS_OR_DEVIATIONS: <None hoặc tối đa 3 gạch đầu dòng ngắn>
```

---

## 5. Khi Nào Nên Chọn Cơ Chế Khác?

- **Chỉ có 1 Stage nhỏ hoặc muốn mở nhiều phiên chat thủ công:** Dùng trực tiếp skill `staged-task-execution`.
- **Pipeline cố định, cần fan-out song song nhiều nhánh đọc/phân tích không cần hỏi duyệt giữa chừng:** Có thể dùng tool `run_workflow` (xem skill `run-workflow`).
- **Tác vụ siêu nhỏ (1–2 file độc lập, hotfix nhanh):** Thực thi trực tiếp, không cần dựng tầng Orchestrator.
